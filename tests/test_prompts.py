"""Prompt 构造单测(rag/generate/prompts.py + generator 的拒答兜底)。

prompt 是纯函数,不发网络:直接把「防幻觉约束 + 编号 + 来源标注」钉死在测试里,
以后改 prompt 若不小心把约束删了,这里会立刻报警。
"""

from rag.generate.generator import generate
from rag.generate.prompts import SYSTEM_PROMPT, build_messages, format_contexts
from rag.types import Chunk, RetrievedChunk


def _ctx(n: int, source: str = "policy.pdf") -> list[RetrievedChunk]:
    return [
        RetrievedChunk(chunk=Chunk(text=f"第{i + 1}条 内容", source=source, chunk_id=i), score=1.0)
        for i in range(n)
    ]


def test_system_prompt_forbids_fabrication():
    assert "只能依据" in SYSTEM_PROMPT
    assert "无法确定" in SYSTEM_PROMPT  # 没依据就拒答
    assert "[编号]" in SYSTEM_PROMPT  # 要求标引用


def test_format_contexts_numbers_from_one():
    text = format_contexts(_ctx(2))
    assert text.startswith("[1] (来源:policy.pdf)")
    assert "\n\n[2] (来源:policy.pdf)" in text


def test_build_messages_structure():
    msgs = build_messages("等待期多久", _ctx(2))
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[0]["content"] == SYSTEM_PROMPT
    assert "【参考资料】" in msgs[1]["content"]
    assert "【问题】" in msgs[1]["content"]
    assert "等待期多久" in msgs[1]["content"]


def test_build_messages_keeps_context_order():
    user_text = build_messages("q", _ctx(2))[1]["content"]
    assert user_text.index("[1]") < user_text.index("[2]")


def test_generate_without_contexts_refuses():
    ans = generate("火星上的紫外线辐射保吗", [])  # 空上下文不该去调 LLM
    assert "无法确定" in ans.text
    assert ans.sources == []
