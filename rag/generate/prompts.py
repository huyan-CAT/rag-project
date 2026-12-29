"""Prompt 模板 —— 系统提示 + 【参考资料】排版。

「仅依据资料 + 标来源 + 没有就拒答」的系统提示,以及【参考资料】的编号排版,都集中在这里:
prompt 是要反复改、也要单独核查的部分,和「调 LLM」的代码分开更好维护、更好单测。
"""

from ..types import RetrievedChunk

# 系统提示:把「仅依据资料 + 标来源 + 没有就拒答」写死,是防幻觉的第一道闸
SYSTEM_PROMPT = (
    "你是严谨的保险客服助手。请严格遵守:\n"
    "1) 只能依据【参考资料】回答,资料里没有的信息,直接说「根据现有资料无法确定」,绝不编造;\n"
    "2) 在用到资料的地方用 [编号] 标注,编号必须是上面资料里真实存在的序号;每个[n] 只用在其原话真正支持的那句话后面,资料里没写的内容不挂编号,不要把多条资料的内容合并到一句里只标一个编号,也不要用没有引用到的编号凑数;\n"
    "3) 回答简洁、用词通俗,面向没有保险背景的普通用户。"
)


def format_contexts(contexts: list[RetrievedChunk]) -> str:
    """把检索到的 chunk 编号排版成【参考资料】块，供 prompt 引用。"""
    blocks = []
    for i, rc in enumerate(contexts, start=1):  # 从1开始
        blocks.append(f"[{i}] (来源:{rc.chunk.source}) {rc.chunk.text}")
    return "\n\n".join(blocks)


def build_messages(query: str, contexts: list[RetrievedChunk]) -> list[dict]:
    """构造发给 LLM 的 messages(纯函数,不发网络,便于单测 / 核查 prompt)。"""
    
    user_prompt = f"【参考资料】\n{format_contexts(contexts)}\n\n【问题】\n{query}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
