"""向量库模块 —— ChromaDB 本地封装,参考文章第 5 章(检索召回)的存储侧。

负责把 chunk 的向量存起来、按相似度查回来。用 ChromaDB 本地持久化,
零运维、clone 即用。参考文章:https://www.wsxdmx.com/projects/rag-system/c/05-retrieval
"""

from pathlib import Path

from .chunker import Chunk


class VectorStore:
    """ChromaDB 向量库封装。chromadb 惰性导入,仅 import 本模块不需要装它。"""

    def __init__(self, persist_dir: Path, collection: str = "rag_docs") -> None:
        """打开 / 新建一个持久化的向量集合。

        Args:
            persist_dir: 本地持久化目录
            collection: 集合名
        """
        import chromadb  # 惰性导入

        self._client = chromadb.PersistentClient(path=str(persist_dir))
        # 关掉 chroma 自带的 embedding(我们自己用 bge-m3 算好向量再传进来)
        # get_or_create_collection：打开一个已存在的向量集合；如果它不存在，就根据给定的配置创建一个新的集合
        self._col = self._client.get_or_create_collection(
            name=collection, metadata={"hnsw:space": "cosine"}  # 指定 HNSW 索引的距离度量方法：余弦距离，不指定的话 chromadb 默认L2（欧几里得距离的平方）
        )

    def add(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        """批量把 chunk 、向量、 元数据 写入库中。

        Args:
            chunks: 文本块列表
            embeddings: 与 chunks 一一对应的向量
        """
        assert len(chunks) == len(embeddings)
        if not chunks:
            return
        # ID 设计。来源+序号，稳定、可去重
        ids = [f"{c.source}#{c.chunk_id}" for c in chunks] 
        # 注意：重复 add 同一批数据，会因 ID 冲突报错 self._col.add，这里用upsert
        self._col.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=[c.text for c in chunks],
            metadatas=[{"source": c.source, "chunk_id": c.chunk_id} for c in chunks],
        )

    def query(self, query_embedding: list[float], top_n: int = 5) -> list[Chunk]:
        """按向量相似度取回最相关的若干 chunk。（用于语义检索）

        Args:
            query_embedding: 查询向量
            top_k: 返回数量

        Returns:
            相似度从高到低的 Chunk 列表
        """
        # ChromaDB 的 query 接口天然按批设计——query_embeddings 接受多个查询向量，这里只传递一个查询query，因此这里取[0]
        res = self._col.query(query_embeddings=[query_embedding], n_results=top_n)
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        return [
            Chunk(
                text=d, 
                source=m.get("source", ""), 
                chunk_id=int(m.get("chunk_id", 0)), 
                metadata=dict(m)
            )
            for d, m in zip(docs, metas)
        ]

    def all_chunks(self) -> list[Chunk]:
        """取出库里所有 chunk，用与BM25路 (BM25 路要在内存重建倒排,需要全量文本)。"""

        res = self._col.get(include=["documents", "metadatas"]) # 只取文本和元数据，不取向量（向量大，BM25 只需要文本）
        docs = res.get("documents", []) or []
        metas = res.get("metadatas", []) or []
        return [
            Chunk(
                text=d, 
                source=m.get("source", ""), 
                chunk_id=int(m.get("chunk_id", 0)), 
                metadata=dict(m)
            )
            for d, m in zip(docs, metas)
        ]

    def count(self) -> int:
        """返回库中已有的 chunk 数量(建库后做健康检查用)。"""
        return self._col.count()
