"""离线建库子包: PDF 加载 → 结构感知切分 → 向量化 → 写入向量库。

模块: loader.py(第3章) / chunker.py(第3章) / embedder.py(第4章) / vectorstore.py(第5章)。
本文件故意不写任何 import: 重型依赖(chromadb / sentence-transformers)都是用到时才
惰性导入, 所以仅 import 本包不会触发模型下载或要求 API key。
"""
