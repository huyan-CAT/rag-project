"""阶段② 在线检索: 问题 → 候选片段。

模块: query_processor.py(Query 改写 / 扩展) / bm25.py(BM25 关键词路) / retriever.py(向量 + BM25 双路 + RRF)
/ reranker.py(Cross-Encoder 重排)。
本文件故意不写任何 import: 重型依赖(chromadb / sentence-transformers / openai)是用到时才惰性导入的。
"""
