"""阶段① 离线建库: 文档 → 切好的片段。

模块: loader.py(加载 PDF / Markdown) / chunker.py(结构感知切分)。
本文件故意不写任何 import: 重型依赖(pypdf)是用到时才惰性导入的。
"""
