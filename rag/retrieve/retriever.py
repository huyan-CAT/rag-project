"""检索模块 —— 混合检索:向量 + BM25 双路召回 + RRF 融合。

向量检索擅长「意思相近」,BM25 擅长「关键词精确命中」,两者互补。
本模块做双路检索 + 融合(RRF),既能查到同义改写,也不漏专有名词。
RRF(Reciprocal Rank Fusion)只看排名不看分数,天然绕开「两套分数量纲不同」的麻烦。
BM25 的关键词路实现在同目录 bm25.py。
"""

import logging

from ..store.embedder import Embedder
from ..store.vectorstore import VectorStore
from ..types import Chunk, RetrievedChunk
from .bm25 import BM25, tokenize

logger = logging.getLogger(__name__)


class Retriever:
    """向量 + BM25 双路混合检索器。"""

    def __init__(self, store: VectorStore, embedder: Embedder, chunks: list[Chunk]) -> None:
        """初始化检索器。

        Args:
            store: 已建好索引的向量库(向量路)
            embedder: 查询向量化器(向量路)
            chunks: 全部 chunk(BM25 路在内存里建倒排)
        """
        self.store = store
        self.embedder = embedder
        self.chunks = chunks
        self._bm25 = BM25([tokenize(c.text) for c in chunks]) if chunks else None

    @staticmethod
    def _key(c: Chunk) -> str:
        return f"{c.source}#{c.chunk_id}"


    def retrieve(self, query: str, top_k: int = 5, top_n: int = 20, rrf_k: int = 60) -> list[RetrievedChunk]:
        """混合检索:两路各取 top_n 候选,再用 RRF 融合,返回 top_k。

        Args:
            query: 用户查询
            top_k: 最终返回数量
            top_n: 每路召回的候选数(候选池越大召回上限越高)
            rrf_k: RRF 常数,经验值 60

        Returns:
            融合排序后的 RetrievedChunk 列表
        """
        ranked_lists: list[list[Chunk]] = []  # 若干路的召回结果，这里是2路

        # 语义查询。向量路(库为空 / 没装 embedding 模型时自动跳过,不至于崩)
        try:
        # 向量路
            qv = self.embedder.encode_query(query)
            ranked_lists.append(self.store.query(qv, top_n=top_n))
        
        except Exception as e:
            logger.debug("查询失误，向量路已跳过: %s", e, exc_info=True)

        # BM25 路
        if self._bm25 is not None:
            scores = self._bm25.bm25_scores(query)
            # order 获取 按bm25 排序后的 chunk_id
            order = sorted(range(len(self.chunks)), key=lambda i: scores[i], reverse=True)  # 从大到小排
            ranked_lists.append([self.chunks[i] for i in order[:top_n] if scores[i] > 0])

        # RRF 融合:每个 chunk 在每个排名表里贡献 1/(rrf_k + 名次)
        fused: dict[str, float] = {}   # 根据 key 记录得到的 RRF分数
        by_key: dict[str, Chunk] = {}  # 根据 key 记录对应的 chunk
        for lst in ranked_lists:   # lst 是某一路的召回结果列表
            for rank, c in enumerate(lst, start=1):
                k = self._key(c)
                fused[k] = fused.get(k, 0.0) + 1.0 / (rrf_k + rank)
                by_key.setdefault(k, c)  # 如果k存在，不修改，如果k不存在，给k写入c。 确保每个 key 只对应"第一次出现"的那个 Chunk 对象

        ordered = sorted(fused.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
        return [RetrievedChunk(
                    chunk=by_key[k], 
                    score=s
                ) 
                for k, s in ordered]
