"""RAG From Zero · 端到端项目核心包。每个子目录 = 流水线的一个阶段:

- types.py       数据契约:LoadedDoc / Chunk / RetrievedChunk / ProcessedQuery / Answer(零依赖)
- config.py      唯一配置入口(路径 / key / 开关 / 默认参数)
- ingest/        阶段① 离线: 文档 → 切好的片段   loader、chunker
- store/         基础设施(离线写 / 在线读共用):   embedder、vectorstore
- retrieve/      阶段② 在线: 问题 → 候选片段      query_processor、bm25、retriever、
                                                 reranker
- generate/      阶段③ 在线: 候选 → 带引用答案    prompts、generator
- pipeline.py    唯一允许 import 所有阶段的「装配车间」,把上面串成完整链路

依赖方向是单向的: ingest / store / retrieve / generate → types(以及 retrieve → store),
各阶段之间不互相 import,只有 pipeline.py 能跨阶段装配。详见 README「项目结构」。

重型依赖(chromadb / sentence-transformers / openai / pypdf)均在用到时才惰性导入,
所以仅 import 本包不会触发模型下载或要求 API key。
"""
