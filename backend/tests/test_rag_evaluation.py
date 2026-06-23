"""Ragas 检索质量评估 — 对比升级前后检索管线效果。

手动运行: pytest tests/test_rag_evaluation.py -v -s

非 CI 阻塞，需要 RAG 引擎已初始化且有真实向量数据。
"""

import json
import sys
from pathlib import Path

import pytest


# 评测数据路径
EVAL_DATA_PATH = Path(__file__).parent / "eval_data.json"


def load_eval_data() -> list[dict]:
    """加载评测数据集。"""
    if not EVAL_DATA_PATH.exists():
        pytest.skip(f"评测数据文件不存在: {EVAL_DATA_PATH}")
    with open(EVAL_DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def require_rag_ready() -> bool:
    """检查 RAG 引擎是否可用。"""
    from app.rag.engine import rag_engine
    return rag_engine.is_ready


def run_chroma_only_retrieval(query: str, top_k: int = 3) -> list[dict]:
    """仅用 Chroma 向量检索（升级前对照）。"""
    from app.rag.engine import rag_engine
    if rag_engine._chroma_retriever is None:
        return []
    hits = rag_engine._chroma_retriever.invoke(query, k=top_k)
    return [
        {
            "chunk_id": h.chunk_id,
            "document_id": h.document_id,
            "source_type": h.source_type,
            "source_title": h.source_title,
            "chunk_text": h.chunk_text,
            "similarity": h.score,
        }
        for h in hits
    ]


def run_upgraded_retrieval(query: str, top_k: int = 3) -> list[dict]:
    """用升级后管线检索（BM25 + RRF + Rerank）。"""
    from app.rag.engine import rag_engine
    return rag_engine.retrieve(query, top_k=top_k)


def compute_simple_mrr(results: list[dict], reference: str) -> float:
    """计算 MRR — 第一个含 reference 关键词的结果的倒数排名。

    简化实现：检查 reference 中的关键文本是否出现在检索结果中。
    """
    if not results:
        return 0.0

    # 从 reference 中提取关键词（取前 15 个中文字符作为锚点）
    ref_key = reference[:15]
    for rank, r in enumerate(results, start=1):
        if ref_key in r["chunk_text"]:
            return 1.0 / rank
    return 0.0


def compute_hit_at_k(results: list[dict], reference: str, k: int = 3) -> int:
    """检查前 k 条结果中是否有包含 reference 关键词的结果。"""
    ref_key = reference[:15]
    for r in results[:k]:
        if ref_key in r["chunk_text"]:
            return 1
    return 0


class TestRagasEvaluation:
    """Ragas 检索质量评估（需要 RAG 引擎已初始化）。"""

    @pytest.fixture(autouse=True)
    def check_rag(self):
        """RAG 未就绪时跳过全部评测。"""
        if not require_rag_ready():
            pytest.skip("RAG 引擎未初始化，跳过评测")

    def test_eval_data_loaded(self):
        """评测数据加载成功。"""
        data = load_eval_data()
        assert len(data) >= 10, f"评测样本不足，当前 {len(data)} 条"

    def test_retrieval_comparison_report(self):
        """输出升级前后检索对比报告。"""
        data = load_eval_data()
        chromo_mrr_total = 0.0
        chromo_hits_total = 0
        upgraded_mrr_total = 0.0
        upgraded_hits_total = 0
        n = len(data)

        print("\n" + "=" * 80)
        print("检索质量对比报告: Chroma-Only vs BM25+RRF+Rerank")
        print("=" * 80)

        for i, item in enumerate(data):
            query = item["query"]
            reference = item["reference"]
            clause_type = item.get("clause_type", "")

            chromo_results = run_chroma_only_retrieval(query)
            upgraded_results = run_upgraded_retrieval(query)

            chromo_mrr = compute_simple_mrr(chromo_results, reference)
            chromo_hit = compute_hit_at_k(chromo_results, reference)
            upgraded_mrr = compute_simple_mrr(upgraded_results, reference)
            upgraded_hit = compute_hit_at_k(upgraded_results, reference)

            chromo_mrr_total += chromo_mrr
            chromo_hits_total += chromo_hit
            upgraded_mrr_total += upgraded_mrr
            upgraded_hits_total += upgraded_hit

            print(f"\n样本 {i+1} [{clause_type}]: {query[:40]}...")
            print(f"  Chroma-Only:    MRR={chromo_mrr:.3f}  Hit@3={chromo_hit}")
            print(f"  Upgraded:       MRR={upgraded_mrr:.3f}  Hit@3={upgraded_hit}")

        print(f"\n{'─' * 60}")
        print(f"汇总 (n={n}):")
        print(f"  Chroma-Only:    平均MRR={chromo_mrr_total/n:.3f}  "
              f"总Hit@3={chromo_hits_total}/{n}  "
              f"Hit率={chromo_hits_total/n*100:.1f}%")
        print(f"  Upgraded:       平均MRR={upgraded_mrr_total/n:.3f}  "
              f"总Hit@3={upgraded_hits_total}/{n}  "
              f"Hit率={upgraded_hits_total/n*100:.1f}%")

        mrr_improvement = upgraded_mrr_total - chromo_mrr_total
        hit_improvement = upgraded_hits_total - chromo_hits_total
        print(f"\n  改善: ΔMRR={mrr_improvement:+.3f}  ΔHit={hit_improvement:+d}")
        print("=" * 80)

        # 验收：升级后不应比升级前差
        assert upgraded_mrr_total >= chromo_mrr_total * 0.9, (
            f"升级后 MRR ({upgraded_mrr_total/n:.3f}) 显著低于升级前 "
            f"({chromo_mrr_total/n:.3f})，降幅超过 10%"
        )
