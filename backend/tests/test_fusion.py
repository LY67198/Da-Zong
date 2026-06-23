"""RRF 融合模块单测。"""
import pytest
from app.rag.fusion import RetrievalHit, rrf_fusion


def make_hit(chunk_id: str, score: float = 0.9) -> RetrievalHit:
    """创建测试用 RetrievalHit。"""
    return RetrievalHit(
        chunk_id=chunk_id,
        document_id="doc-1",
        source_type="法规",
        source_title="测试文档",
        chunk_text=f"测试文本 {chunk_id}",
        score=score,
    )


class TestRRFFusion:
    """RRF 融合单测。"""

    def test_both_empty(self):
        """两边都为空返回空列表。"""
        result = rrf_fusion([], [])
        assert result == []

    def test_one_empty_returns_other(self):
        """一边为空时返回另一边全部结果。"""
        hits = [make_hit("c1"), make_hit("c2")]
        result = rrf_fusion(hits, [])
        assert len(result) == 2
        assert [h.chunk_id for h in result] == ["c1", "c2"]

        result = rrf_fusion([], hits)
        assert len(result) == 2

    def test_merge_both_sides(self):
        """两路各有不同结果时合并。"""
        a = [make_hit("c1", 0.9), make_hit("c2", 0.8)]
        b = [make_hit("c3", 0.7), make_hit("c4", 0.6)]
        result = rrf_fusion(a, b)
        assert len(result) == 4

    def test_dedup_by_chunk_id(self):
        """相同 chunk_id 在两路都出现时去重。"""
        a = [make_hit("c1", 0.9), make_hit("c2", 0.8)]
        b = [make_hit("c1", 0.7), make_hit("c3", 0.6)]
        result = rrf_fusion(a, b)
        assert len(result) == 3

    def test_rrf_boosts_shared_items(self):
        """同一 chunk 在两路都出现时 RRF 分数更高，排在前面。"""
        a = [make_hit("shared", 0.5), make_hit("only_a", 0.9)]
        b = [make_hit("shared", 0.3), make_hit("only_b", 0.9)]
        result = rrf_fusion(a, b)
        # shared 出现在两边的 rank1，得分最高
        assert result[0].chunk_id == "shared"

    def test_respects_input_order(self):
        """输入已排序时，RRF rank 正确反映原始排序。"""
        a = [make_hit("best", 0.99), make_hit("good", 0.8), make_hit("ok", 0.5)]
        b = []
        result = rrf_fusion(a, b)
        # best(rank1) > good(rank2) > ok(rank3)
        assert result[0].chunk_id == "best"
        assert result[1].chunk_id == "good"
        assert result[2].chunk_id == "ok"

    def test_custom_k(self):
        """k 值影响分数但不影响排序。"""
        a = [make_hit("c1", 0.9)]
        b = [make_hit("c2", 0.7)]
        result_default = rrf_fusion(a, b, k=60)
        result_custom = rrf_fusion(a, b, k=10)
        # 不同 k 排第一个的都是 c1
        assert result_default[0].chunk_id == "c1"
        assert result_custom[0].chunk_id == "c1"
