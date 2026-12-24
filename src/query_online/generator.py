"""答案生成模块 —— 参考文章第 9 章(带引用的答案生成)。

把检索到的上下文塞进 prompt,调 LLM 生成答案,并要求标注引用来源,
做到「有据可查、不瞎编」。
"""

from dataclasses import dataclass, field
import re

from .. import config
from .retriever import RetrievedChunk

# 系统提示:把「仅依据资料 + 标来源 + 没有就拒答」写死,是防幻觉的第一道闸
_SYSTEM_PROMPT = (
    "你是严谨的保险客服助手。请严格遵守:\n"
    "1) 只能依据【参考资料】回答,资料里没有的信息,直接说「根据现有资料无法确定」,绝不编造;\n"
    "2) 在用到资料的地方用 [编号] 标注,编号必须是上面资料里真实存在的序号;每个[n] 只用在其原话真正支持的那句话后面,资料里没写的内容不挂编号,不要把多条资料的内容合并到一句里只标一个编号,也不要用没有引用到的编号凑数;\n"
    "3) 回答简洁、用词通俗,面向没有保险背景的普通用户。"
)


@dataclass
class Answer:
    """生成的答案 + 引用来源。"""

    text: str  # 答案正文
    sources: list[str] = field(default_factory=list)  # 引用到的来源文件名


def _format_contexts(contexts: list[RetrievedChunk]) -> str:
    """把检索到的 chunk 编号排版成【参考资料】块，供 prompt 引用。"""
    blocks = []
    for i, rc in enumerate(contexts, start=1):  # 从1开始
        blocks.append(f"[{i}] (来源:{rc.chunk.source}) {rc.chunk.text}")
    return "\n\n".join(blocks)


def build_messages(query: str, contexts: list[RetrievedChunk]) -> list[dict]:
    """构造发给 LLM 的 messages(纯函数,不发网络,便于单测 / 核查 prompt)。"""
    user_prompt = f"【参考资料】\n{_format_contexts(contexts)}\n\n【问题】\n{query}"
    return [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def generate(query: str, contexts: list[RetrievedChunk]) -> Answer:
    """基于检索到的上下文生成带引用的答案。

    Args:
        query: 用户问题
        contexts: 检索 / 重排后的上下文

    Returns:
        Answer:答案正文 + 来源列表
    """
    if not contexts:  # 没检索到 → 拒答,而不是让模型瞎编
        return Answer(text="根据现有资料无法确定。没有检索到与该问题相关的内容。", sources=[])
    print(f"【答案生成】正在生成最终答案……")
    from langchain_openai import ChatOpenAI  # 惰性导入

    llm = ChatOpenAI(
        model=config.LLM_MODEL,
        api_key=config.DEEPSEEK_API_KEY, 
        base_url=config.DEEPSEEK_BASE_URL,
        temperature=config.LLM_TEMPERATURE,
        )
    resp = llm.invoke(build_messages(query, contexts))
    text = resp.content or ""
    
    # 只需要保留答案真正引用到的来源 并且 瞎编的丢弃
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text) if 1 <= int(n) <= len(contexts)})
    if cited:
        sources = [f"[{i}] {contexts[i - 1].chunk.source}#{contexts[i - 1].chunk.chunk_id}"
                   for i in cited] # contexts的序号从1开始，【1】对应context[0]
    else:
        # 模型没写编号 -> 把全部资料编号出来，方便人工核对
        sources =[f"[{i}] {rc.chunk.source}#{rc.chunk.chunk_id}" for i, rc in enumerate(contexts, 1)]
    return Answer(text=text, sources=sources)  