"""BM25 模块单测(rag/retrieve/bm25.py)。

只依赖标准库(jieba 有则用、没则退字级),所以无论装没装都能跑。
"""

from rag.retrieve.bm25 import BM25, tokenize


def test_tokenize_returns_non_empty_tokens_without_blanks():
    tokens = tokenize("核 辐射 保不保")
    assert tokens
    assert all(t.strip() for t in tokens)  # 不产出空白 token
    assert all(" " not in t for t in tokens)


def test_bm25_prefers_document_with_query_terms():
    docs = [tokenize("核辐射不保"), tokenize("等待期九十天")]
    bm25 = BM25(docs)
    scores = bm25.bm25_scores("核辐射")
    assert len(scores) == 2  # 每个 chunk 一个分
    assert scores[0] > scores[1]


def test_bm25_no_overlap_scores_zero():
    bm25 = BM25([tokenize("等待期九十天")])
    assert bm25.bm25_scores("核辐射") == [0.0]


def test_bm25_rare_term_weights_more():
    # 用单字词,保证 jieba(词级)和字级兜底分出来的 token 一致:
    # 「乙」只在 1 篇出现(df=1),「甲」两篇都有(df=2) → 前者 IDF 更高
    bm25 = BM25([tokenize("甲 乙"), tokenize("甲 丙")])
    assert bm25.df["乙"] == 1 and bm25.df["甲"] == 2
    assert bm25._idf("乙") > bm25._idf("甲")


def test_bm25_empty_corpus():
    bm25 = BM25([])
    assert bm25.avgdl == 0.0
    assert bm25.bm25_scores("核辐射") == []
