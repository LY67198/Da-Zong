"""DashScope Reranker 单测。"""
import pytest
from unittest.mock import MagicMock, patch

from app.rag.fusion import RetrievalHit
from app.rag.reranker import DashScopeReranker


def make_hit(chunk_id: str, text: str = "", score: float = 0.8) -> RetrievalHit:
    """创建测试用 RetrievalHit。"""
    return RetrievalHit(
        chunk_id=chunk_id,
        document_id="doc-1",
        source_type="法规",
        source_title="测试文档",
        chunk_text=text or f"测试文本 {chunk_id}",
        score=score,
    )


class TestDashScopeReranker:
    """DashScopeReranker 单测。"""

    def test_is_ready_with_key(self, monkeypatch):
        """settings 有 API Key 时 is_ready 为 True。"""
        monkeypatch.setattr("app.rag.reranker.settings.qwen_api_key", "test-key")
        reranker = DashScopeReranker()
        assert reranker.is_ready

    def test_is_ready_without_key(self, monkeypatch):
        """settings 无 API Key 时 is_ready 为 False。"""
        monkeypatch.setattr("app.rag.reranker.settings.qwen_api_key", "")
        reranker = DashScopeReranker()
        assert not reranker.is_ready

    def test_empty_candidates_returns_empty(self):
        """候选集为空时返回空列表。"""
        reranker = DashScopeReranker()
        result = reranker.rerank("查询", [])
        assert result == []

    def test_fewer_candidates_than_top_n(self):
        """候选数 ≤ top_n 时直接返回全部，不调用 API。"""
        reranker = DashScopeReranker()
        candidates = [make_hit("c1"), make_hit("c2")]
        result = reranker.rerank("查询", candidates, top_n=5)
        assert len(result) == 2
        assert result == candidates

    def test_api_failure_fallback(self, monkeypatch):
        """API 调用失败时回退到截断 top_n。"""
        # 清空 API Key 确保调用必定失败
        monkeypatch.setattr("app.rag.reranker.settings.qwen_api_key", "")
        reranker = DashScopeReranker()
        candidates = [make_hit(f"c{i}") for i in range(10)]
        result = reranker.rerank("查询", candidates, top_n=3)
        assert len(result) == 3
        # 截断取前 3 条
        assert result[0].chunk_id == "c0"
        assert result[1].chunk_id == "c1"

    def test_api_success_reorders(self):
        """API 调用成功时按 relevance_score 重新排序。"""
        reranker = DashScopeReranker()
        candidates = [
            make_hit("c0", "文本A"),
            make_hit("c1", "文本B"),
            make_hit("c2", "文本C"),
            make_hit("c3", "文本D"),
        ]

        # Mock API 返回：c2 最相关(0.95), c0 次之(0.7), c3 第三(0.5)
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.output.results = [
            {"index": 2, "relevance_score": 0.95},
            {"index": 0, "relevance_score": 0.70},
            {"index": 3, "relevance_score": 0.50},
        ]

        with patch.object(reranker, "_call_rerank_api", return_value=[
            candidates[2].__class__(**{**candidates[2].__dict__, "score": 0.95}),
            candidates[0].__class__(**{**candidates[0].__dict__, "score": 0.70}),
            candidates[3].__class__(**{**candidates[3].__dict__, "score": 0.50}),
        ]):
            result = reranker.rerank("查询", candidates, top_n=3)

        assert len(result) == 3
        assert result[0].chunk_id == "c2"
        assert result[1].chunk_id == "c0"
        assert result[2].chunk_id == "c3"
        assert result[0].score == 0.95
        assert result[1].score == 0.70
