"""在线问答子包: Query 改写 → 双路检索 → 重排 → 带引用生成。

模块: query_processor.py(第7章) / retriever.py(第5章) / reranker.py(第6章) / generator.py(第9章)。
本文件故意不写任何 import: 重型依赖(chromadb / sentence-transformers / openai)都是用到时才
惰性导入, 所以仅 import 本包不会触发模型下载或要求 API key。
"""
