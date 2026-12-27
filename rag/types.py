"""数据契约 —— 各阶段之间传递的 5 个数据结构,集中定义、零依赖。

为什么单独一个模块:
- 以前 Chunk 在 chunker、LoadedDoc 在 loader、RetrievedChunk 在 retriever、
  ProcessedQuery 在 query_processor、Answer 在 generator,下游为了拿一个数据类
  就得跨阶段 import 上游模块(例如 retriever 为了 Chunk 去 import chunker),
  依赖方向就乱了。
- 现在所有阶段只依赖本模块:ingest / store / retrieve / generate → types。
  本模块只 import dataclasses,不引入任何重型依赖。
"""

from dataclasses import dataclass, field


@dataclass
class LoadedDoc:
    """加载后的单篇文档。"""

    source: str  # 文件名,用于溯源(答案里告诉用户出处)
    text: str  # 抽取出的全文纯文本
    metadata: dict = field(default_factory=dict)  # 页数、字数等附加信息


@dataclass
class Chunk:
    """切分后的一个文本块。"""

    text: str  # 这一块的文本
    source: str  # 来源文件名(溯源用)
    chunk_id: int  # 在所属文档内的序号
    metadata: dict = field(default_factory=dict)


@dataclass
class RetrievedChunk:
    """检索结果:一个 chunk 加上它的相关性得分(这里是 RRF 融合分)。"""

    chunk: Chunk
    score: float  # RRF 融合分数，分数来自两路查询：语义检索 和 BM25


@dataclass
class ProcessedQuery:
    """处理后的查询:一条规范化主查询 + 若干扩展查询。"""

    original: str  # 用户原始问题
    rewritten: str  # 改写后的规范查询
    expansions: list[str] = field(default_factory=list)  # 同义 / 多角度扩展查询

    def all_queries(self) -> list[str]:
        """主查询 + 扩展去重,供检索逐个尝试。"""
        seen, out = set(), []
        for q in [self.rewritten, *self.expansions, self.original]:
            q = q.strip()
            if q and q not in seen:
                seen.add(q)
                out.append(q)
        return out


@dataclass
class Answer:
    """生成的答案 + 引用来源。"""

    text: str  # 答案正文
    sources: list[str] = field(default_factory=list)  # 引用到的来源文件名
