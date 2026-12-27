# RAG From Zero · 端到端项目

> 一个**真正能跑**的 RAG 系统:DeepSeek + ChromaDB + bge-m3。切分 / 检索融合 / 重排 / Prompt / 引用全手写;
> **只有「调 LLM」这一步用了 `langchain-openai` 的 `ChatOpenAI` 薄封装**(不依赖 LangChain 的链 / Agent / 检索封装)。
---

## 两条上手路径

| 路径 | 需要什么 | 用来干嘛 |
|------|---------|---------|
| 🅰️ **快速体验**(30 秒) | 只要 DeepSeek key | 不建库、不下模型,关键词检索 + LLM,先确认「能跑出答案」 |
| 🅱️ **完整链路**(推荐) | key + 本地模型(约 2GB) | 向量+BM25 检索 → 重排 → 带引用生成,就是文章讲的那套 |

> 下面命令用 macOS / Linux 的 `python3` / `pip3`;Windows 换成 `python` / `pip`(或 `py -3`)。跑不通看 [TROUBLESHOOTING.md](../TROUBLESHOOTING.md)。

### 路径 A:快速体验

```bash
cd rag_project
pip3 install openai pypdf reportlab rich         # 轻量依赖即可
cp .env.example .env                              # 填入 DEEPSEEK_API_KEY
python3 scripts/generate_synthetic_data.py        # 造 8 份虚构保险语料(6 PDF + 2 Markdown)
python3 scripts/quickstart.py "等待期是多少天?"    # 朴素检索 + LLM,秒出答案
```

### 路径 B:完整链路

```bash
cd rag_project
pip3 install -r requirements.txt                  # 含 chromadb + sentence-transformers
cp .env.example .env                              # 填入 DEEPSEEK_API_KEY
python3 scripts/generate_synthetic_data.py        # 造测试语料(PDF + Markdown)
python3 scripts/build_index.py                     # 切分 + bge-m3 向量化 + 入 ChromaDB(只需一次)
python3 scripts/ask.py "核辐射保不保?"            # 改写→双路检索→重排→带引用生成
```

预期输出(大意):

```
💬 提问:核辐射保不保?

答案:
根据条款,核爆炸、核辐射或核污染属于「责任免除」范围,不予赔付 [1]。
来源:insurance_policy_v1.pdf
```

> 申请 DeepSeek key:https://platform.deepseek.com/api_keys

---

## 先跑一下冒烟测试(不需要 key、不下模型)

想在装一堆依赖之前,先确认核心逻辑没问题?跑这个零依赖测试:

```bash
python3 tests/smoke_test.py
```

它用「假 Embedder + 内存向量库」替换重型组件,但**真实地**跑切分、向量+BM25+RRF 融合、
Query 改写、带引用 prompt 构造、拒答——几秒钟验证整条装配链路逻辑正确。

---

## 项目结构

```
rag_project/
├── README.md                  ← 你正在看的文件
├── requirements.txt           ← 依赖(已钉版本)
├── .env.example               ← 配置模板,复制成 .env 填 key
│
├── rag/                       ← 核心包:按流水线阶段分层,每个模块对应教程一章,全部已实现
│   ├── config.py              ← 集中配置(路径 / key / 各种默认参数)
│   ├── types.py               ← 数据契约:LoadedDoc / Chunk / RetrievedChunk / ProcessedQuery / Answer(零依赖)
│   ├── pipeline.py            ← 唯一「装配车间」:把下面各阶段串成完整链路(build_index / ask)
│   ├── ingest/                ← 阶段① 离线建库: 文档 → chunk
│   │   ├── loader.py          ← PDF / Markdown 加载(第 3 章)
│   │   └── chunker.py         ← 结构感知切分(第 3 章)
│   ├── store/                 ← 基础设施(离线写 / 在线读共用)
│   │   ├── embedder.py        ← bge-m3 向量化(第 4 章,惰性加载)
│   │   └── vectorstore.py     ← ChromaDB 封装(第 5 章)
│   ├── retrieve/              ← 阶段② 在线检索: 问题 → 候选片段
│   │   ├── query_processor.py ← Query 改写 / 扩展(第 7 章,无 key 自动降级规则版)
│   │   ├── retriever.py       ← 向量 + BM25 双路 + RRF 融合(第 5 章)
│   │   └── reranker.py        ← Cross-Encoder 重排(第 6 章,惰性加载)
│   └── generate/              ← 阶段③ 在线生成: 候选片段 → 带引用的答案
│       └── generator.py       ← 调 LLM 生成带引用的答案 + 拒答(第 9 章)
│
├── scripts/
│   ├── generate_synthetic_data.py  ← 合成测试语料(PDF + Markdown)
│   ├── quickstart.py               ← 路径 A:免建库快速体验
│   ├── build_index.py              ← 路径 B:建索引(向量库)
│   └── ask.py                      ← 路径 B:完整链路问答
│
├── tests/
│   └── smoke_test.py          ← 零依赖冒烟测试(核查装配逻辑)
│
├── data/
│   ├── sample_docs/           ← 合成测试语料(运行脚本后生成,.gitignore)
│   ├── index/                 ← 索引数据(向量库,build_index 后生成,.gitignore,可随时重建)
│   └── eval/sample_qa.jsonl   ← 评估集:20 道问答 + 标准答案(配合第 10 章评估)
```

> 重型依赖(chromadb / sentence-transformers / langchain-openai / pypdf)都是**惰性导入**——只 import
> `rag` 不会触发模型下载或要求 key,所以冒烟测试和 CI 能零依赖跑起来。
>
> 分层依赖方向是单向的:`ingest/`、`store/`、`retrieve/`、`generate/` 都只依赖 `types.py`
> (数据契约);`retrieve/` 另外会用到 `store/` 的 `embedder`(查询也要向量化)和
> `vectorstore`(读向量库)——问答阶段读库和嵌入是必经一步。各阶段之间不互相 import,
> 跨阶段装配只发生在 `pipeline.py`。

## 配置分三层(改配置前先看这里)

`.env` 和 `rag/config.py` 不是两种平级的「配置文件」,而是两层:
`.env` 只提供原始键值 → `config.py` 负责默认值、类型转换、派生路径和校验。

| 层 | 放什么 | 例子 | 入库? |
|---|---|---|---|
| `.env`(本机私有) | 敏感信息、换机器就不同的值、能力开关 | `DEEPSEEK_API_KEY`、`LLM_MODEL`、`INDEX_DIR`、`USE_RERANK` | ❌(模板 `.env.example` 入库) |
| `rag/config.py`(代码) | 所有默认值、类型转换、派生路径、启动校验 | `PROJECT_ROOT`、`DATA_DIR`、`INDEX_DIR`、`CHUNK_SIZE`、`validate_config()` | ✅ |
| 实验配置(评估时,后续引入) | 会影响指标、必须可复现的参数 | `chunk_size`、`top_k` | ✅ 随评估结果一起记录 |

一个值该放哪,依次问四句:

1. **是密钥 / token 吗?** → `.env`,绝不能进代码仓库
2. **换台机器就要改吗?**(索引目录、模型名、网关地址) → `.env`
3. **不改代码想临时开关吗?**(没显卡先关重排、没 key 先关改写) → `.env`
   (模板里以注释示例给出,不设默认值)
4. **改它会影响 Recall@k 等指标吗?** → **不要**放 `.env`。`.env` 不入库、不记录,
   放进去就会出现「同样的代码、同样的评估集,却跑出不同结果且无从追溯」——
   这类参数属于实验配置,要跟结果一起存档

两条机制提醒:

- `load_dotenv()` 默认 `override=False`:shell 里已有的环境变量**优先于** `.env`
- 默认值写在 `config.py` 里,所以没有 `.env` 也能 import、能跑冒烟测试;
  `.env` 只写「要和默认值不一样的那几项」(模板里的 `sk-your-key-here` 会被
  `validate_config()` 识别为「未填」并给出中文提示)

## 参考文章

`rag/` 每个模块都对应教程中的一章:

| 模块 | 参考文章 |
|------|---------|
| `ingest/loader.py` / `ingest/chunker.py` | [第 3 章 · 文档预处理与切分](https://www.wushixiongai.com/projects/rag-system/c/03-chunking) |
| `store/embedder.py` | [第 4 章 · Embedding 选型](https://www.wushixiongai.com/projects/rag-system/c/04-embedding) |
| `store/vectorstore.py` / `retrieve/retriever.py` | [第 5 章 · 检索召回](https://www.wushixiongai.com/projects/rag-system/c/05-retrieval) |
| `retrieve/reranker.py` | [第 6 章 · 重排与检索优化](https://www.wushixiongai.com/projects/rag-system/c/06-reranking) |
| `retrieve/query_processor.py` | [第 7 章 · Query 理解与改写](https://www.wushixiongai.com/projects/rag-system/c/07-query-understanding) |
| `generate/generator.py` | [第 9 章 · 上下文问答与引用溯源](https://www.wushixiongai.com/projects/rag-system/c/09-citation) |
| `data/eval/sample_qa.jsonl` | [第 10 章 · 系统评估与上线优化](https://www.wushixiongai.com/projects/rag-system/c/10-evaluation) |

## 测试数据说明

`scripts/generate_synthetic_data.py` 生成 8 份**完全虚构**的保险语料(6 PDF + 2 Markdown):

- `insurance_policy_v1.pdf` —— 主条款(等待期 90 天、犹豫期 15 天、现金价值公式、核辐射除外等)
- `claim_guide.pdf` —— 理赔指南(报案、资料、时效、拒赔原因)
- `product_brochure.pdf` —— 产品手册(营销口吻,与条款互为「同一事实不同表述」)
- `health_disclosure.pdf` —— 健康告知与投保须知
- `premium_and_cash_value.pdf` —— 费率与现金价值
- `group_accident_policy.pdf` —— 团体意外险条款(干扰文档:数字与个人版刻意不同,检验检索会不会「串台」)
- `faq.md` —— 常见问题 FAQ(交叉主题的 Markdown 文档)
- `service_guide.md` —— 客户服务指南(长尾问题的 Markdown 文档)

内容刻意与教程文章的案例呼应,方便你用代码亲手复现文章里讲到的现象。

## 常见问题

> 跨平台命令、`command not found: pip`、`SSL: CERTIFICATE_VERIFY_FAILED` 等通用问题见仓库根的 [TROUBLESHOOTING.md](../TROUBLESHOOTING.md)。

- **`❌ 缺少 DEEPSEEK_API_KEY`**:`cp .env.example .env` 后编辑 `.env` 填入即可。
- **`pip3 install` 慢 / 卡在 torch、chromadb**:`sentence-transformers` 会带 PyTorch,体积大;
  建议国内镜像:`pip3 install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple`。
  只想跑路径 A 的话,装 `openai pypdf reportlab rich` 就够了。
- **`ask.py` 提示向量库是空的**:先 `python3 scripts/build_index.py` 建库;或用 `quickstart.py` 免建库。
- **没装 sentence-transformers / chromadb,只想验证逻辑**:跑 `python3 tests/smoke_test.py`(零依赖)。
- **想关掉重排 / 改写先跑通**:在 `.env` 里设 `USE_RERANK=0`、`USE_QUERY_REWRITE=0`。
- **PDF 里中文乱码**:本项目用 reportlab 内置 `STSong-Light` 字体生成,跨平台正常。
