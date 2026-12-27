"""pytest 公共配置:把项目根加进 sys.path,并提供通用夹具与「假组件」。

单测都遵循同一原则:**零依赖、不联网、不加载模型**。
chromadb / sentence-transformers / langchain-openai 这些重家伙用假对象替身
(和 tests/smoke_test.py 一个思路),所以 `pytest -q` 几秒就能跑完。

用法:在 rag_project/ 下执行 `pytest -q`
"""

import sys
from pathlib import Path

import pytest

# 让测试直接 `from rag import ...`,不必 pip install -e
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.types import Chunk  # noqa: E402  必须在 sys.path 调整之后

# 公共测试文本:刻意仿保险条款的「第N条」结构
POLICY_TEXT = (
    "第一条 责任范围 本保险承保意外伤害导致的身故或残疾。"
    "第二条 责任免除 下列情形不承担给付责任:核爆炸、核辐射或核污染;酒后驾驶。"
    "第三条 等待期 本产品等待期为 90 天,自合同生效日起算,意外伤害不受等待期限制。"
    "第四条 犹豫期 本产品犹豫期为 15 天,犹豫期内可无理由退保并全额退还保费。"
)


class FakeEmbedder:
    """把文本映射成固定维度的「词袋计数」向量:完全本地、零依赖。"""

    DIM = 64

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.DIM
        for ch in text:
            v[ord(ch) % self.DIM] += 1.0
        return v

    def encode(self, texts):
        return [self._vec(t) for t in texts]

    def encode_query(self, query):
        return self._vec(query)


class FakeStore:
    """内存版向量库:按余弦相似度返回最近的 chunk(替代 ChromaDB)。"""

    def __init__(self, chunks, embedder):
        self.chunks = chunks
        self.vecs = embedder.encode([c.text for c in chunks])
        self.calls = 0

    @staticmethod
    def _cos(a, b):
        dot = sum(x * y for x, y in zip(a, b))
        na = sum(x * x for x in a) ** 0.5
        nb = sum(y * y for y in b) ** 0.5
        return dot / (na * nb) if na and nb else 0.0

    def query(self, query_embedding, top_n=5):
        self.calls += 1
        scored = sorted(
            range(len(self.chunks)),
            key=lambda i: self._cos(query_embedding, self.vecs[i]),
            reverse=True,
        )
        return [self.chunks[i] for i in scored[:top_n]]

    def all_chunks(self):
        return self.chunks


@pytest.fixture
def policy_text() -> str:
    """一段仿条款文本(4 条,供切分 / 检索测试用)。"""
    return POLICY_TEXT


@pytest.fixture
def chunks(policy_text) -> list[Chunk]:
    """手工构造 4 个 chunk(不经过 chunker,让检索测试不受切分实现影响)。"""
    return [
        Chunk(text="第一条 责任范围 本保险承保意外伤害导致的身故或残疾。", source="policy.pdf", chunk_id=0),
        Chunk(text="第二条 责任免除 下列情形不承担给付责任:核爆炸、核辐射或核污染;酒后驾驶。", source="policy.pdf", chunk_id=1),
        Chunk(text="第三条 等待期 本产品等待期为 90 天,自合同生效日起算。", source="policy.pdf", chunk_id=2),
        Chunk(text="第四条 犹豫期 本产品犹豫期为 15 天,犹豫期内可无理由退保。", source="policy.pdf", chunk_id=3),
    ]


@pytest.fixture
def fake_embedder() -> FakeEmbedder:
    """假嵌入器(词袋计数向量)。"""
    return FakeEmbedder()


@pytest.fixture
def fake_store(chunks, fake_embedder) -> FakeStore:
    """假向量库(内存余弦相似度)。"""
    return FakeStore(chunks, fake_embedder)
