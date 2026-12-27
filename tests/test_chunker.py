"""切分模块单测(rag/ingest/chunker.py)。

关注三件事:切得出块、块的元数据/序号正确、在条款与 Markdown 标题边界上下刀。
"""

from rag.ingest.chunker import chunk_doc, chunk_text
from rag.types import LoadedDoc


def test_chunk_text_basic_contract(policy_text):
    chunks = chunk_text(policy_text, chunk_size=60, chunk_overlap=15, source="policy.pdf")
    assert len(chunks) >= 3
    assert [c.chunk_id for c in chunks] == list(range(len(chunks)))  # 序号连续、从 0 开始
    assert all(c.source == "policy.pdf" for c in chunks)
    assert all(c.text.strip() for c in chunks)  # 不出空块
    assert all(getattr(c, "metadata", None) for c in chunks)  # 带元数据,便于溯源


def test_chunk_text_respects_target_size(policy_text):
    chunks = chunk_text(policy_text, chunk_size=60, chunk_overlap=15, source="policy.pdf")
    # 句子边界对齐可能略微超出目标(不会把句子拦腰切断),但不能失控
    assert all(len(c.text) <= 90 for c in chunks)


def test_chunk_text_cuts_at_article_boundary(policy_text):
    chunks = chunk_text(policy_text, chunk_size=60, chunk_overlap=15, source="policy.pdf")
    assert any(c.text.startswith("第") for c in chunks)  # 优先在「第N条」处下刀


def test_chunk_text_cuts_at_markdown_heading():
    text = "# 常见问题\n" + "等待期 90 天。" * 20 + "\n## 客户服务\n" + "客服热线 400-000-0000。" * 10
    chunks = chunk_text(text, chunk_size=60, chunk_overlap=10, source="faq.md")
    assert any(c.text.startswith("# 常见问题") for c in chunks)  # 一级标题独立成块
    assert any("## 客户服务" in c.text for c in chunks)  # 标题本身不被拦腰切断


def test_chunk_doc_wraps_loaded_doc(policy_text):
    doc = LoadedDoc(source="policy.pdf", text=policy_text)
    chunks = chunk_doc(doc, chunk_size=60, chunk_overlap=15)
    assert len(chunks) >= 3
    assert all(c.source == "policy.pdf" for c in chunks)


def test_chunk_text_empty_input_returns_nothing():
    assert chunk_text("   \n\t ", chunk_size=60, chunk_overlap=15, source="empty.md") == []
