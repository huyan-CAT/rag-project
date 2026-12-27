"""检索模块单测(rag/retrieve/retriever.py):双路召回 + RRF 融合 + 兜底。

向量库和嵌入器都用 conftest 里的假件,不联网、不加载模型。
"""

from rag.retrieve.retriever import Retriever


def _retriever(chunks, fake_store, fake_embedder) -> Retriever:
    return Retriever(fake_store, fake_embedder, chunks)


def test_retrieve_hits_keyword_chunk(chunks, fake_store, fake_embedder):
    hits = _retriever(chunks, fake_store, fake_embedder).retrieve("核辐射保不保", top_k=3, top_n=10)
    assert hits
    assert any("核辐射" in h.chunk.text for h in hits)


def test_rrf_scores_are_descending(chunks, fake_store, fake_embedder):
    hits = _retriever(chunks, fake_store, fake_embedder).retrieve("等待期", top_k=4, top_n=10)
    assert all(hits[i].score >= hits[i + 1].score for i in range(len(hits) - 1))


def test_result_keys_are_unique(chunks, fake_store, fake_embedder):
    hits = _retriever(chunks, fake_store, fake_embedder).retrieve("责任免除", top_k=4, top_n=10)
    keys = [f"{h.chunk.source}#{h.chunk.chunk_id}" for h in hits]
    assert len(keys) == len(set(keys))  # 两路召回同一 chunk 只算一次(按 key 去重)


def test_top_k_limits_results(chunks, fake_store, fake_embedder):
    hits = _retriever(chunks, fake_store, fake_embedder).retrieve("等待期", top_k=2, top_n=10)
    assert len(hits) <= 2


def test_vector_path_is_used(chunks, fake_store, fake_embedder):
    _retriever(chunks, fake_store, fake_embedder).retrieve("等待期", top_k=3, top_n=10)
    assert fake_store.calls > 0


def test_vector_path_failure_falls_back_to_bm25(chunks, fake_embedder):
    class BrokenStore:
        """向量路炸掉(没装模型 / 库坏了)时,BM25 路仍应给出结果。"""

        def query(self, query_embedding, top_n=5):
            raise RuntimeError("vector path down")

    hits = Retriever(BrokenStore(), fake_embedder, chunks).retrieve("核辐射", top_k=3, top_n=10)
    assert hits
    assert any("核辐射" in h.chunk.text for h in hits)


def test_empty_corpus_returns_no_hits(fake_embedder):
    class EmptyStore:
        """空库:向量路返回空,BM25 路也没得查。"""

        def query(self, query_embedding, top_n=5):
            return []

    assert Retriever(EmptyStore(), fake_embedder, []).retrieve("核辐射") == []
