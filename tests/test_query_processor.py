"""Query 改写模块单测(rag/retrieve/query_processor.py)。

只测「无 key / 关改写」的规则兜底:结果稳定、不联网。
"""

import pytest

from rag import config
from rag.retrieve.query_processor import has_llm_key, process_query
from rag.types import ProcessedQuery


@pytest.fixture
def no_llm(monkeypatch):
    """强制走规则改写(不管本机 .env 有没有配 key)。"""
    monkeypatch.setattr(config, "USE_QUERY_REWRITE", False)
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "")


def test_rule_rewrite_removes_fillers(no_llm):
    pq = process_query("请问一下等待期是多少天呀?")
    assert "请问" not in pq.rewritten and "呀" not in pq.rewritten
    assert "等待期" in pq.rewritten  # 核心词不能丢
    assert pq.expansions == []


def test_rewrite_keeps_original_question(no_llm):
    pq = process_query("核辐射保不保")
    assert pq.original == "核辐射保不保"


def test_all_queries_dedupes_and_keeps_rewritten_first():
    pq = ProcessedQuery(original="核辐射保不保", rewritten="核辐射", expansions=["核辐射", "核污染赔付吗"])
    assert pq.all_queries() == ["核辐射", "核污染赔付吗", "核辐射保不保"]


def test_all_queries_drops_blank():
    pq = ProcessedQuery(original="  ", rewritten="等待期", expansions=["  "])
    assert pq.all_queries() == ["等待期"]

# 测试has_llm_key()
# 有 api_key 但是传入""
def test_has_llm_key_false_when_empty(monkeypatch):
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "")
    assert has_llm_key() is False

#  api_key 传入占位符 sk-your-key-here
def test_has_llm_key_false_for_placeholder(monkeypatch):
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "sk-your-key-here")
    assert has_llm_key() is False

# 有“真正”的 api_key
def test_has_llm_key_true_with_real_looking_key(monkeypatch):
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "sk-0123456789abcdef")
    assert has_llm_key() is True


# rewrite 开关打开，api_key 传入占位符 sk-your-key-here， 不llm改写
def test_rewrite_on_but_no_key_falls_back_to_rule(monkeypatch):
    """开关开着、key 是占位符时,不改 network 也能确定走的是规则版"""
    monkeypatch.setattr(config, "USE_QUERY_REWRITE", True)
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "sk-your-key-here")
    pq = process_query("请问一下等待期是多少天呀?")
    assert "请问" not in pq.rewritten and "呀" not in pq.rewritten
    assert "等待期" in pq.rewritten
    assert pq.expansions == []
