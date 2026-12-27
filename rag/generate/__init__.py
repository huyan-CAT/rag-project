"""阶段③ 在线生成: 候选片段 → 带引用的答案。

模块: prompts.py(系统提示 + 【参考资料】排版) / generator.py(拼 Prompt 调 DeepSeek / 抽取引用)。
本文件故意不写任何 import: 重型依赖(openai SDK)是用到时才惰性导入的。
"""
