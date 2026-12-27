"""BM25 关键词检索 —— 检索召回的「关键词路」。

向量检索擅长「意思相近」,BM25 擅长「关键词精确命中」,两者互补。
retriever 把本模块的 BM25 排名与向量路排名用 RRF 融合(见 retriever.py)。

本模块只依赖标准库(jieba 可选),不碰向量库 / 模型,可单独 import、单独单测。
"""

import math
import re


def tokenize(text: str) -> list[str]:
    """分词:优先用 jieba(词级,更准);  没装就退到字级。两者都能让 BM25 跑起来。"""
    try:
        import jieba  # 可选依赖

        return [t for t in jieba.cut(text) if t.strip()]
    except Exception:
        # re.sub(pattern, repl, string) 把匹配 pattern 的部分替换成 repl。\s 匹配任意空白
        return [ch for ch in re.sub(r"\s", "", text)]  # 字级兜底


class BM25:
    """最小可用的 BM25 实现。"""

    def __init__(self, docs_tokens: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = docs_tokens
        self.N = len(docs_tokens)
        self.avgdl = sum(len(d) for d in docs_tokens) / self.N if self.N else 0.0
        # 统计词频，每个字在所有文章中出现的次数
        self.df: dict[str, int] = {}
        
        for d in docs_tokens:
            for t in set(d):   # set 去重:同一篇里出现几次只算 1
                self.df[t] = self.df.get(t, 0) + 1

    def _idf(self, t: str) -> float:
        n = self.df.get(t, 0)
        return math.log(1 + (self.N - n + 0.5) / (n + 0.5))

    def bm25_scores(self, query: str) -> list[float]:
        """获得 BM25 分数"""
        out = []  # len(out) = chunk 数量
        for doc in self.docs:
            score, dl = 0.0, len(doc)
            for t in tokenize(query):
                if t not in doc: continue  # 这个字文档里没有 → 不贡献分
                f = doc.count(t)           # 词频 TF:这个字在文档里出现几次
                tf = f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / (self.avgdl or 1)))
                score += self._idf(t) * tf
            out.append(score)
        return out
