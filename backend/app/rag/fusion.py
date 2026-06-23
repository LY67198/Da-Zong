"""RRF (Reciprocal Rank Fusion) 融合模块 — 合并 BM25 和向量检索结果。

纯函数，无副作用，无外部依赖。
"""

from dataclasses import dataclass, field


@dataclass
class RetrievalHit:
    """统一检索结果 — BM25 和 Chroma 检索器共用此结构。"""
    chunk_id: str
    document_id: str
    source_type: str
    source_title: str
    chunk_text: str
    score: float  # BM25 分数 或 0-1 向量相似度


def rrf_fusion(
    results_a: list[RetrievalHit],
    results_b: list[RetrievalHit],
    k: int = 60,
) -> list[RetrievalHit]:
    """对两路检索结果做 RRF 融合，按 chunk_id 去重合并。

    RRF 公式: score = Σ 1/(k + rank_i)，rank 从 1 开始。
    两路结果已按各自 score 降序排列（调用方保证）。
    单边为空时直接返回另一边。

    Args:
        results_a: 第一路检索结果（如 BM25）
        results_b: 第二路检索结果（如 Chroma）
        k: RRF 平滑参数，默认 60

    Returns:
        融合后按 RRF 分数降序排列的 RetrievalHit 列表
    """
    if not results_a:
        return list(results_b)
    if not results_b:
        return list(results_a)

    rrf_scores: dict[str, tuple[float, RetrievalHit]] = {}

    for rank, hit in enumerate(results_a, start=1):
        rrf = 1.0 / (k + rank)
        if hit.chunk_id in rrf_scores:
            rrf_scores[hit.chunk_id] = (rrf_scores[hit.chunk_id][0] + rrf, hit)
        else:
            rrf_scores[hit.chunk_id] = (rrf, hit)

    for rank, hit in enumerate(results_b, start=1):
        rrf = 1.0 / (k + rank)
        if hit.chunk_id in rrf_scores:
            rrf_scores[hit.chunk_id] = (rrf_scores[hit.chunk_id][0] + rrf, hit)
        else:
            rrf_scores[hit.chunk_id] = (rrf, hit)

    sorted_items = sorted(rrf_scores.values(), key=lambda x: x[0], reverse=True)
    return [hit for _, hit in sorted_items]
