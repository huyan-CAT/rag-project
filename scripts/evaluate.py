"""离线评估脚本 —— 检索质量评估(Hit@k / MRR)。

只评「检索段」:对 data/eval/sample_qa.jsonl 里每道题,走和 ask.py 一样的
改写 → 多查询双路召回 → 重排,看题目的期望来源(source 字段)有没有出现在
top-K 上下文里,算 Hit@1 / Hit@3 / Hit@5 和 MRR。
生成质量(答案对不对、引用准不准)不在这里评——那要额外判分,留给人工 / 后续 LLM-as-judge。

用法:
  python scripts/evaluate.py                 # 默认:规则改写 + 不重排(快、免费、可复现)
  python scripts/evaluate.py --rerank        # 加 Cross-Encoder 重排(要加载重排模型)
  python scripts/evaluate.py --rewrite       # 开 LLM 改写(要 DEEPSEEK_API_KEY;没有就自动降级规则版)
  python scripts/evaluate.py --top-k 3 --limit 10 --out report.json

注意:改写/重排开关是 config 的模块级常量(import 时读环境变量),
所以本脚本按 CLI 参数**显式**覆盖它们(.env 里的设置在这里不生效),保证结果可复现。
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rich.console import Console
from rich.table import Table

console = Console()

# 关心的命中名次:Hit@1 / @3 / @5
CUTOFFS = (1, 3, 5)
# source 为这些值的题是「超纲/无依据」题,答「查不到」才是对的 → 不计入召回统计
NO_SOURCE = {"", "none", "None", "null"}


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    p = argparse.ArgumentParser(description="离线评估检索质量:Hit@k / MRR(不调 LLM 生成)")
    p.add_argument("--qa", default=None, help="评估集 jsonl(默认 data/eval/sample_qa.jsonl)")
    p.add_argument("--top-k", type=int, default=None, help="每题看前 K 条上下文(默认 config.RERANK_TOP_K)")
    p.add_argument("--limit", type=int, default=0, help="只跑前 N 题(调试用)")
    p.add_argument("--rewrite", action="store_true", help="开启 LLM 查询改写(需要 key)")
    p.add_argument("--rerank", action="store_true", help="开启 Cross-Encoder 重排(要加载模型)")
    p.add_argument("--out", default=None, help="把逐题结果 + 汇总写成 JSON 文件")
    return p.parse_args()


def load_qa(path: Path, limit: int = 0) -> list[dict]:
    """读评估集(jsonl 一行一题)。"""
    items = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return items[:limit] if limit > 0 else items


def first_hit_rank(sources: list[str], target: str) -> int | None:
    """期望来源第一次出现在第几名(从 1 开始);没出现返回 None。"""
    for i, s in enumerate(sources, start=1):
        if s == target:
            return i
    return None


def _short(text: str, width: int = 18) -> str:
    """表格里太长的文本截断,避免撑爆终端。"""
    return text if len(text) <= width else text[:width] + "…"


result_keys = ("id", "question", "expected_source", "rank", "sources", "elapsed_ms")


def main() -> None:
    args = parse_args()

    # 必须在 import rag 之前设好:config 在 import 时就把开关读成模块级常量了
    os.environ["USE_QUERY_REWRITE"] = "1" if args.rewrite else "0"
    os.environ["USE_RERANK"] = "1" if args.rerank else "0"

    from rag import config
    from rag.pipeline import RAGPipeline
    from rag.retrieve.query_processor import has_llm_key, process_query

    qa_path = Path(args.qa) if args.qa else config.EVAL_DIR / "sample_qa.jsonl"
    if not qa_path.is_file():
        console.print(f"[red]❌ 找不到评估集:{qa_path}[/red]")
        sys.exit(1)
    top_k = args.top_k or config.RERANK_TOP_K
    items = load_qa(qa_path, args.limit)

    # 改写「实际生效」的模式:没可用 key 时 query_processor 会静默降级成规则版,
    llm_rewrite = args.rewrite and has_llm_key()
    rewrite_mode = "LLM" if llm_rewrite else "规则"
    if args.rewrite and not has_llm_key():
        console.print("[yellow]⚠️  --rewrite 需要 DEEPSEEK_API_KEY:当前没有可用 key,本次实际按规则改写跑[/yellow]")

    console.print(f"📏 评估集:[bold]{qa_path}[/bold]({len(items)} 题),看前 [bold]{top_k}[/bold] 条上下文")
    console.print("🔧 装配 pipeline(首次会加载 bge-m3,可能要等一会儿)…")

    pipe = RAGPipeline()
    if pipe.store.count() == 0:
        console.print("[red]❌ 向量库是空的,先建库:python scripts/build_index.py[/red]")
        sys.exit(1)

    rerank_on = pipe.reranker is not None  # 实际生效的重排(由 config.USE_RERANK 决定)

    console.print(
        f"[dim]配置:chunk_size={config.CHUNK_SIZE} overlap={config.CHUNK_OVERLAP} "
        f"库中 chunk={pipe.store.count()} 改写={rewrite_mode} "
        f"重排={'开' if rerank_on else '关'}[/dim]\n"
    )

    table = Table(header_style="bold")
    table.add_column("id", justify="right")
    table.add_column("问题")
    table.add_column("期望来源")
    table.add_column("名次", justify="right")
    table.add_column("返回来源(top-3)")

    results: list[dict] = []
    ranks: list[int | None] = []  # 参与计分的题,记它的命中名次(没命中记 None)
    skipped: list[int] = []  # 拒答题(无期望来源),不计入召回统计
    for item in items:
        question, expected = item["question"], item.get("source", "none")
        t0 = time.perf_counter()
        contexts = pipe._retrieve_contexts(process_query(question))[:top_k]
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        sources = [rc.chunk.source for rc in contexts]

        if expected in NO_SOURCE:  # 拒答题:只看它返回了什么,不参与 Hit@k / MRR
            skipped.append(item.get("id", 0))
            table.add_row(str(item.get("id", "")), _short(question), str(expected), "-", "不计分(拒答题)")
            rank = None
        else:
            rank = first_hit_rank(sources, expected)
            ranks.append(rank)
            table.add_row(
                str(item.get("id", "")),
                _short(question),
                expected,
                str(rank) if rank else "✗",
                ", ".join(sources[:3]) or "-",
            )
        results.append({
            "id": item.get("id"),
            "question": question,
            "expected_source": expected,
            "rank": rank,
            "sources": sources,
            "elapsed_ms": elapsed_ms,
        })
    console.print(table)

    n = len(ranks)
    hits = {k: sum(1 for r in ranks if r is not None and r <= k) for k in CUTOFFS}
    mrr = sum(1.0 / r for r in ranks if r is not None) / n if n else 0.0
    summary = {
        "scored_questions": n,
        "skipped_questions": len(skipped),
        **{f"hit@{k}": hits[k] for k in CUTOFFS},
        "mrr": round(mrr, 4),
    }

    console.print()
    console.print(f"[bold]📊 汇总(计分 {n} 题,跳过拒答题 {len(skipped)} 题,top-{top_k})[/bold]")
    for k in CUTOFFS:
        rate = hits[k] / n if n else 0.0
        console.print(f"  Hit@{k}: {hits[k]}/{n}({rate:.1%})")
    console.print(f"  MRR:{mrr:.4f}")
    console.print(
        f"[dim]  配置:chunk_size={config.CHUNK_SIZE} overlap={config.CHUNK_OVERLAP} "
        f"改写={rewrite_mode} 重排={'开' if rerank_on else '关'} top_k={top_k}[/dim]"
    )

    if args.out:
        out_path = Path(args.out)
        report = {
            "config": {
                "qa": str(qa_path),
                "top_k": top_k,
                "rewrite": "llm" if llm_rewrite else "rule",
                "rewrite_requested": bool(args.rewrite),  # 传了 --rewrite 但没 key 时实际是 rule
                "rerank": rerank_on,
                "chunk_size": config.CHUNK_SIZE,
                "chunk_overlap": config.CHUNK_OVERLAP,
                "retrieve_top_n": config.RETRIEVE_TOP_N,
                "index_chunks": pipe.store.count(),
                "embedding_model": config.EMBEDDING_MODEL,
                "reranker_model": config.RERANKER_MODEL if rerank_on else None,
            },
            "summary": summary,
            "results": results,
        }
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        console.print(f"[dim]报告已写入:{out_path}[/dim]")


if __name__ == "__main__":
    main()
