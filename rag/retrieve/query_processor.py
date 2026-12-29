"""Query 理解与改写模块。

用户的原始问题往往口语、含糊、缺关键词。先做改写 / 扩展再检索,
在查询与文档措辞不一致的样本上可能改善召回;是否提升以及延迟、成本代价,
需要在同一评估集和运行配置下实测。

两条路径:
- 有 DeepSeek key 且开启改写 → 调 LLM 做规范化改写 + 同义扩展(效果好);
- 没 key / 关闭 → 规则兜底:去掉口语词(保证无 key 也能跑通,不崩)。
"""

import json
import re

from .. import config
from ..types import ProcessedQuery

# 口语 / 无意义词,规则兜底时删掉
_FILLER = ["请问", "麻烦问下", "我想问一下", "想了解一下", "一下", "请", "啊", "呢", "呀", "吧", "哈"]


def _rule_rewrite(query: str) -> str:
    """规则兜底改写:删口语词、去首尾标点空白。"""
    q = query
    for f in _FILLER:
        q = q.replace(f, "")
    return q.strip(" ?？!!。,,") or query.strip()


def _llm_rewrite(query: str) -> ProcessedQuery:
    """调 DeepSeek 做改写 + 扩展,要求输出 JSON,解析失败则回退规则版。"""
    from langchain_openai import ChatOpenAI  # 惰性导入

    llm = ChatOpenAI(
        model=config.LLM_MODEL,
        api_key=config.DEEPSEEK_API_KEY, 
        base_url=config.DEEPSEEK_BASE_URL,
        temperature=0.2
        )
    
    prompt = (
        "你是检索查询改写器。把用户问题改写成更书面、更贴近文档表达的一句话,写入rewritten，"
        "并给出 1-3 个同义/不同角度的扩展查询(用于提高召回)，写入expansions。\n"
        '只输出 JSON,格式:{"rewritten": "...", "expansions": ["...", "..."]}\n\n'
        f"用户问题:{query}"
    )
    resp = llm.invoke(prompt)
    # 获取模型回复
    raw = resp.content or ""
    m = re.search(r"\{.*\}", raw, re.S)  # 容忍模型多输出的解释文字。re.S 即 re.DOTALL 标志，让 . 匹配换行符，默认时是不匹配的
    try:
        data = json.loads(m.group(0)) if m else {}
        rewritten = (data.get("rewritten") or "").strip() or _rule_rewrite(query)
        expansions = [e.strip() 
                        for e in (data.get("expansions") or [])
                        if isinstance(e, str) and e.strip()
                    ]
        
        return ProcessedQuery(
            original=query, 
            rewritten=rewritten, 
            expansions=expansions[:3]
        )
    # 兜底
    except (ValueError, AttributeError):
        return ProcessedQuery(
            original=query, 
            rewritten=_rule_rewrite(query)
        )


def has_llm_key() -> bool:
    """判断是否配了可用的 DeepSeek key(模板占位符 sk-your-key-here 视为未填)。
    """
    key = config.DEEPSEEK_API_KEY
    return bool(key) and not key.startswith("sk-your-key")


def process_query(query: str) -> ProcessedQuery:
    """开关。对原始查询做理解、改写与扩展。

    Args:
        query: 用户原始问题

    Returns:
        ProcessedQuery
    """
    has_key = has_llm_key()
    # 有开关，是否开启改写
    if config.USE_QUERY_REWRITE and has_key:
        try:
            return _llm_rewrite(query)
        except Exception:
            pass  # 网络/额度问题不该让整个问答挂掉,降级到规则版
    # 没有就兜底只改口语词、去标点
    return ProcessedQuery(original=query, rewritten=_rule_rewrite(query))
