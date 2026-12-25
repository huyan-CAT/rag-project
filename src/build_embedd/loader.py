"""文档加载模块 —— 参考文章第 3 章(文档预处理与切分)的「加载」环节。

把磁盘上的文档读成纯文本 + 元数据,交给下游切分。
支持两种格式:PDF(pypdf 抽文本)、Markdown(直接读 UTF-8 文本)。
参考文章:https://www.wsxdmx.com/projects/rag-system/c/03-chunking
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

# 加载时认的后缀:PDF 走 load_pdf,Markdown 走 load_markdown
PDF_SUFFIXES = {".pdf"}
MARKDOWN_SUFFIXES = {".md", ".markdown"}


@dataclass
class LoadedDoc:
    """加载后的单篇文档。"""

    source: str  # 文件名,用于溯源(答案里告诉用户出处)
    text: str  # 抽取出的全文纯文本
    metadata: dict = field(default_factory=dict)  # 页数、字数等附加信息


def load_pdf(path: Path) -> LoadedDoc:
    """加载单个 PDF 文件为 LoadedDoc。

    Args:
        path: PDF 文件路径

    Returns:
        LoadedDoc:含全文文本与来源元数据
    """
    from pypdf import PdfReader  # 惰性导入:只有真用到 PDF 时才依赖 pypdf

    reader = PdfReader(str(path))
    pages = [page.extract_text() or "" for page in reader.pages]
    text = "\n".join(pages)
    return LoadedDoc(
        source=path.name,
        text=text,
        metadata={"num_pages": len(pages), "num_chars": len(text)},
    )


def load_markdown(path: Path) -> LoadedDoc:
    """加载单个 Markdown 文件为 LoadedDoc(直接读 UTF-8 文本)。

    Args:
        path: Markdown 文件路径

    Returns:
        LoadedDoc:含全文文本与来源元数据
    """
    text = path.read_text(encoding="utf-8")
    return LoadedDoc(
        source=path.name,
        text=text,
        metadata={"format": "markdown", "num_chars": len(text)},
    )


def load_dir(dir_path: Path) -> list[LoadedDoc]:
    """加载目录下所有受支持的文档(PDF + Markdown,不递归子目录)。

    Args:
        dir_path: 存放文档的目录(默认 data/sample_docs/)

    Returns:
        LoadedDoc 列表,每个文件一个(用 sorted 按文件名排序,保证可复现)
    """
    docs: list[LoadedDoc] = []
    for path in sorted(p for p in Path(dir_path).iterdir() if p.is_file()):
        suffix = path.suffix.lower()
        if suffix in PDF_SUFFIXES:
            doc = load_pdf(path)
        elif suffix in MARKDOWN_SUFFIXES:
            doc = load_markdown(path)
        else:  # 其它格式(图片、docx 等)暂不支持,直接跳过
            continue
        if doc.text.strip():
            docs.append(doc)
        else:  # 抽不出文本(例如扫描件 PDF):跳过但要说一声,别让它无声消失
            logger.warning("跳过未抽出文本的空文档(可能是扫描件?): %s", path.name)
    return docs
