"""基础设施: 离线写、在线读都要用的两件东西。

模块: embedder.py(bge-m3 向量化,第 4 章) / vectorstore.py(ChromaDB 封装,第 5 章)。
本文件故意不写任何 import: 重型依赖(chromadb / sentence-transformers)是用到时才惰性导入的。
"""
