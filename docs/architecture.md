# 架构说明

> 给「要改代码 / 要调参」的人看:每个文件夹管什么、依赖往哪个方向走、
> 一个问题从输入到答案经过哪些函数、评估闭环怎么走。
> 模块对应的教程链接见根目录 [README](../README.md) 的「参考文章」表。

## 1. 全貌

```
离线建库(一次性):  data/sample_docs/ → 加载(loader) → 切分(chunker) → 向量化(embedder) → 入库(vectorstore)
在线问答(每次)  :  问题 → 改写/扩展(query_processor) → 双路召回(vectorstore + bm25) → RRF 融合(retriever)
                            → 重排(reranker) → 带引用生成(prompts + generator) → 答案 + 来源
```

两条链只有 `rag/pipeline.py` 知道怎么把零件拼起来;其余模块都是「输入什么、输出什么」
一目了然的纯零件。

## 2. 目录与职责

| 路径 | 阶段 | 职责 | 重型依赖(惰性导入) |
|---|---|---|---|
| `rag/config.py` | 配置 | 所有默认值 / 开关 / 派生路径(import 时读 `.env`) | python-dotenv(可选) |
| `rag/types.py` | 契约 | 5 个数据类,零依赖 | 无 |
| `rag/pipeline.py` | 装配 | `build_index()` / `ask()` / `_retrieve_contexts()` | 间接依赖 |
| `rag/ingest/loader.py` | ① 离线 | PDF / Markdown → `LoadedDoc` | pypdf |
| `rag/ingest/chunker.py` | ① 离线 | `LoadedDoc` → `list[Chunk]`(结构感知 + 句子边界 + overlap) | 无 |
| `rag/store/embedder.py` | 基础设施 | 文本 → 归一化向量(bge-m3) | sentence-transformers |
| `rag/store/vectorstore.py` | 基础设施 | ChromaDB 读写(余弦) | chromadb |
| `rag/retrieve/query_processor.py` | ② 在线 | 改写 + 扩展(无 key 自动降级规则版) | langchain-openai |
| `rag/retrieve/bm25.py` | ② 在线 | 关键词路:分词 + BM25 打分 | jieba(可选) |
| `rag/retrieve/retriever.py` | ② 在线 | 双路召回 + RRF 融合 | 无 |
| `rag/retrieve/reranker.py` | ② 在线 | Cross-Encoder 精排 | sentence-transformers |
| `rag/generate/prompts.py` | ③ 在线 | 系统提示 + 【参考资料】排版 + `build_messages()`(纯函数) | 无 |
| `rag/generate/generator.py` | ③ 在线 | 调 LLM + 抽取被引用来源(一个都没引用就全列出) | langchain-openai |
| `scripts/*.py` | 入口 | CLI:建库 / 问答 / 评估,用 `rich` 渲染用户可见输出 | — |
| `tests/smoke_test.py` | 测试 | 零依赖冒烟:假件替换重型组件,验证装配链路 | 无 |
| `tests/test_*.py` | 测试 | pytest 单测,同样零依赖(公共夹具在 `tests/conftest.py`) | 无 |

## 3. 依赖方向

```
scripts/{build_index,ask,evaluate}.py
        └── rag/pipeline.py
                ├── rag/ingest/{loader, chunker}
                ├── rag/store/{embedder, vectorstore}
                ├── rag/retrieve/{query_processor, bm25, retriever, reranker}
                └── rag/generate/{prompts, generator}

所有阶段只依赖: rag/types.py(数据契约) + rag/config.py(配置常量)
```

三条硬规则:

1. **阶段之间不互相 import**。唯一例外是 `retriever` 为了类型标注 import
   `store.embedder` / `store.vectorstore`(检索本来就要读库、要做查询向量化)。
   想跨阶段组合,去 `pipeline.py`。
2. **重型依赖一律函数内 import**(`chromadb` / `sentence_transformers` / `pypdf` /
   `langchain_openai` / `jieba`)。所以 `import rag` 不下载模型、不要 key,
   单测和冒烟测试才能零依赖跑起来。
3. **库内不 print、不配 logging handler**。`rag/` 里用 `logging.getLogger(__name__)`
   打过程日志(改写结果用 `info`,检索候选数 / 重排条数用 `debug`),默认静默;
   用户可见的表格 / 答案渲染都在 `scripts/` 里用 `rich` 做。
   想看过程日志,在入口脚本里加一行
   `logging.basicConfig(level=logging.INFO, format="%(message)s")`。

## 4. 数据契约(`rag/types.py`)

| 数据类 | 谁产出 | 谁消费 | 关键字段 |
|---|---|---|---|
| `LoadedDoc` | `ingest/loader` | `ingest/chunker` | `source`, `text`, `metadata` |
| `Chunk` | `ingest/chunker`、`store/vectorstore` | `retriever` / `reranker` / `prompts` | `text`, `source`, `chunk_id`, `metadata` |
| `RetrievedChunk` | `retrieve/retriever`、`retrieve/reranker` | `generate` / `pipeline` | `chunk`, `score` |
| `ProcessedQuery` | `retrieve/query_processor` | `pipeline` / `retriever` | `original`, `rewritten`, `expansions`, `all_queries()` |
| `Answer` | `generate/generator` | `scripts/ask.py` | `text`, `sources` |

`chunk_id` 在文档内从 0 递增,`f"{source}#{chunk_id}"` 是全局唯一 key:
向量库的 id、候选池去重、评估命中判定都用它。

## 5. 一次问答的调用链

```
scripts/ask.py
  └── RAGPipeline.ask(query)
        ├── query_processor.process_query(query) → ProcessedQuery
        ├── RAGPipeline._retrieve_contexts(pq)
        │     ├── for q in pq.all_queries()[:3]:
        │     │       retriever.retrieve(q, top_k=RETRIEVE_TOP_N, top_n=RETRIEVE_TOP_N)
        │     │         ├── 向量路: embedder.encode_query → vectorstore.query
        │     │         ├── BM25 路: bm25.bm25_scores → 取分数 > 0 的前 top_n
        │     │         └── RRF 融合: Σ 1/(60 + 名次),按 key 去重
        │     ├── 合并多查询候选池(同 key 取高分)
        │     └── USE_RERANK 开? reranker.rerank(pq.rewritten, 候选, top_k=RERANK_TOP_K)
        │                      : 候选[:RERANK_TOP_K]
        └── generator.generate(query, contexts)
              ├── prompts.build_messages → system + 【参考资料】+【问题】
              ├── ChatOpenAI(DeepSeek).invoke
              └── 正则抽 [n] → 只留被引用的来源(一个都没引用就把全部列出)
```

`_retrieve_contexts()` 从 `ask()` 里拆出来就是为了评估:它只返回 top-K 上下文、
不调 LLM,`scripts/evaluate.py` 直接复用它。

## 6. 离线建库

```
scripts/build_index.py
  └── RAGPipeline.build_index()
        ├── loader.load_dir(DATA_DIR)            # 只认 .pdf / .md / .markdown,空文档跳过并 warning
        ├── chunker.chunk_doc(doc, CHUNK_SIZE, CHUNK_OVERLAP)
        ├── embedder.encode([...])               # bge-m3,normalize
        ├── vectorstore.add(chunks, embeddings)  # upsert,id = source#chunk_id
        └── _refresh_retriever()                 # BM25 路要全量文本,建完立刻重建
```

`data/index/` 在 `.gitignore` 里:随时可删、可重建。

> ⚠️ 改 `CHUNK_SIZE` / `CHUNK_OVERLAP` 后**必须重建索引**,否则库里的 chunk 还是旧切法的,
> 检索和评估看到的就不是同一批数据。

## 7. 评估闭环

```
改参数 → python scripts/build_index.py → python scripts/evaluate.py [--out report.json] → 对比指标
        ↑                                                                                     │
        └──────────────── 不劣于旧值才保留,否则回退 ←────────────────────────────────────────┘
```

指标定义(全部按**文档级**命中算:期望 `source` 出现在 top-K 里就算中):

- **Hit@k**:期望来源出现在前 k 条上下文的题数 / 计分题数
- **MRR**:每题取「命中的最小名次 r」→ 1/r(没命中记 0),再对所有计分题求平均

评估集 `data/eval/sample_qa.jsonl` 共 20 题:19 题有期望来源,`source=none` 的 1 道超纲题是
拒答题,**单列不计入 Hit/MRR**(检索段本来就该返回点什么,拒答是生成段的事)。

基线(2026-12-27,`CHUNK_SIZE=512` / `CHUNK_OVERLAP=50` / 库中 9 个 chunk / 规则改写 + 不重排):

| 指标 | 值 |
|---|---|
| Hit@1 | 7/19(36.8%) |
| Hit@3 | 17/19(89.5%) |
| Hit@5 | 19/19(100.0%) |
| MRR | 0.6404 |

## 8. 扩展指引

| 想改什么 | 改哪里 |
|---|---|
| 切分策略(按标题 / 按长度 / 按语义) | `rag/ingest/chunker.py` |
| 关键词路(停用词、同义词、分词器) | `rag/retrieve/bm25.py` |
| 融合方式(换 RRF / 加权求和) | `rag/retrieve/retriever.py` |
| 重排模型 / 候选数量 | `config.RERANKER_MODEL` / `RETRIEVE_TOP_N` |
| 系统提示、资料排版、引用格式 | `rag/generate/prompts.py` |
| 评估指标(Recall@k、引用准确率…) | `scripts/evaluate.py` |
| 新文档格式(docx / html) | `rag/ingest/loader.py` 的 `load_*` + 后缀集合 |
| 新阶段(如增量索引 hash manifest) | 新建 `rag/<阶段>/` 模块,只依赖 `types.py`,在 `pipeline.py` 里装配 |
