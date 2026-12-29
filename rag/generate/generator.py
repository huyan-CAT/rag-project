"""答案生成模块 —— 带引用的答案生成。

把检索到的上下文塞进 prompt,调 LLM 生成答案,并要求标注引用来源,
做到「有据可查、不瞎编」。

prompt 模板与【参考资料】排版在 generate/prompts.py;本模块只管「调 LLM + 收引用」。
"""

import logging
import re

from .. import config
from ..types import Answer, RetrievedChunk
from .prompts import build_messages

logger = logging.getLogger(__name__)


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
    
    logger.info("【答案生成】调用 %s 生成答案(上下文 %d 条)", config.LLM_MODEL, len(contexts))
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
