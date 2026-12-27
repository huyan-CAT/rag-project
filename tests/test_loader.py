"""加载模块单测(rag/ingest/loader.py)。

只测不需要真 PDF 的部分:Markdown 直读、目录筛选、排序、空文档跳过。
(PDF 走 pypdf,属于重型依赖,交给 scripts/build_index.py 的真实运行验证。)
"""

from rag.ingest.loader import load_dir, load_markdown


def test_load_markdown_reads_utf8(tmp_path):
    p = tmp_path / "faq.md"
    p.write_text("# 常见问题\n\n等待期 90 天。", encoding="utf-8")
    doc = load_markdown(p)
    assert doc.source == "faq.md"
    assert "等待期 90 天" in doc.text
    assert doc.metadata["format"] == "markdown"
    assert doc.metadata["num_chars"] == len(doc.text)


def test_load_dir_only_supported_suffixes(tmp_path):
    (tmp_path / "a.md").write_text("等待期 90 天。", encoding="utf-8")
    (tmp_path / "b.markdown").write_text("犹豫期 15 天。", encoding="utf-8")
    (tmp_path / "c.txt").write_text("不支持的后缀,应被跳过。", encoding="utf-8")
    (tmp_path / "d.docx").write_text("同样跳过。", encoding="utf-8")

    docs = load_dir(tmp_path)
    assert [d.source for d in docs] == ["a.md", "b.markdown"]  # 按文件名排序,结果可复现


def test_load_dir_skips_empty_documents(tmp_path):
    (tmp_path / "empty.md").write_text("  \n\t ", encoding="utf-8")  # 抽不出文本
    (tmp_path / "ok.md").write_text("等待期 90 天。", encoding="utf-8")

    docs = load_dir(tmp_path)
    assert [d.source for d in docs] == ["ok.md"]  # 空文档被跳过(而不是塞个空 chunk 下游)


def test_load_dir_empty_directory(tmp_path):
    assert load_dir(tmp_path) == []
