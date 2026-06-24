"""Ragas 检索质量评估 — 对比 Chroma-Only 与 BM25+RRF+Rerank 管线。

使用 Ragas context_precision 和 context_recall 两个 LLM 评测指标，
替代原先基于 reference[:15] 子串匹配的简化 MRR/Hit@3 计算。

运行方式:
  pytest tests/test_rag_evaluation.py -v -s
  pytest tests/test_rag_evaluation.py -v -s -k "comparison"  # 仅跑对比报告
"""

import json
import sys
from pathlib import Path

import pytest

# ── 兼容性修复：Ragas 0.4.x 需要 langchain_community.chat_models.vertexai ──
_VERTEXAI_SHIM = Path(__file__).resolve().parent.parent / ".venv" / "Lib" / "site-packages" / "langchain_community" / "chat_models" / "vertexai.py"
if not _VERTEXAI_SHIM.exists():
    _VERTEXAI_SHIM.parent.mkdir(parents=True, exist_ok=True)
    _VERTEXAI_SHIM.write_text(
        '"""Compatibility shim for Ragas."""\n'
        'from langchain_google_vertexai.chat_models import ChatVertexAI  # noqa\n'
    )
    (_VERTEXAI_SHIM.parent / "__init__.py").touch()

from ragas.metrics._context_precision import ContextPrecision  # noqa: E402
from ragas.metrics._context_recall import ContextRecall  # noqa: E402
from ragas import SingleTurnSample, EvaluationDataset  # noqa: E402
from ragas import evaluate as ragas_evaluate  # noqa: E402


# 评测数据路径
EVAL_DATA_PATH = Path(__file__).parent / "eval_data.json"

# 每次评测自动输出的结果文档
RESULTS_REPORT_PATH = Path(__file__).parent / "ragas_results_latest.md"


def load_eval_data() -> list[dict]:
    """加载评测数据集。"""
    if not EVAL_DATA_PATH.exists():
        pytest.skip(f"评测数据文件不存在: {EVAL_DATA_PATH}")
    with open(EVAL_DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _ensure_rag_ready() -> bool:
    """确保 RAG 引擎已初始化（pytest 环境下需手动初始化）。"""
    from app.rag.engine import rag_engine
    if not rag_engine.is_ready:
        rag_engine.initialize()
    return rag_engine.is_ready


def _create_judge_llm():
    """创建 Ragas 评测用 LLM（DeepSeek via OpenAI 兼容接口）。

    直接构造 InstructorLLM 而非通过 llm_factory，确保 max_tokens=4096
    对长 ground_truth 文本的结构化输出不会被截断。
    """
    from app.core.config import settings
    from openai import OpenAI
    import instructor
    from ragas.llms import InstructorLLM
    from ragas.llms.base import InstructorModelArgs

    client = OpenAI(
        api_key=settings.api_key,
        base_url=settings.base_url,
    )
    patched_client = instructor.from_openai(client, mode=instructor.Mode.JSON)
    model_args = InstructorModelArgs(max_tokens=4096, temperature=0.0)
    return InstructorLLM(
        client=patched_client,
        model=settings.model,
        provider="openai",
        model_args=model_args,
    )


def run_chroma_only_retrieval(query: str, top_k: int = 3) -> list[str]:
    """仅用 Chroma 向量检索，返回 chunk_text 列表。"""
    from app.rag.engine import rag_engine
    if rag_engine._chroma_retriever is None:
        return []
    hits = rag_engine._chroma_retriever.invoke(query, k=top_k)
    return [h.chunk_text for h in hits]


def run_upgraded_retrieval(query: str, top_k: int = 3) -> list[str]:
    """升级管线检索（BM25 + RRF + Rerank），返回 chunk_text 列表。"""
    from app.rag.engine import rag_engine
    results = rag_engine.retrieve(query, top_k=top_k)
    return [r["chunk_text"] for r in results]


def _build_dataset(queries: list[str], references: list[str], results: list[list[str]]) -> EvaluationDataset:
    """构建 Ragas EvaluationDataset。

    Args:
        queries: 查询文本列表
        references: ground truth 答案列表
        results: 每个查询对应的检索结果（chunk_text 列表）

    Returns:
        Ragas EvaluationDataset
    """
    samples: list[SingleTurnSample] = []
    for query, ref, ctxs in zip(queries, references, results):
        samples.append(SingleTurnSample(
            user_input=query,
            retrieved_contexts=ctxs,
            reference=ref,
        ))
    return EvaluationDataset(samples=samples)


class TestRagasEvaluation:
    """Ragas 检索质量评估（需要 RAG 引擎已初始化 + LLM 可访问）。"""

    @pytest.fixture(autouse=True)
    def check_rag(self):
        """RAG 未就绪时自动初始化，初始化失败则跳过评测。"""
        if not _ensure_rag_ready():
            pytest.skip("RAG 引擎初始化失败，跳过评测")

    def test_eval_data_loaded(self):
        """评测数据加载成功。"""
        data = load_eval_data()
        assert len(data) >= 10, f"评测样本不足，当前 {len(data)} 条"
        for item in data:
            assert "ground_truth" in item, f"样本缺少 ground_truth 字段: {item.get('query', '')[:30]}"

    def test_ragas_context_precision_standalone(self):
        """验证 Ragas context_precision 可正常运行（单样本冒烟测试）。"""
        llm = _create_judge_llm()

        sample = SingleTurnSample(
            user_input="银行承兑汇票的付款期限",
            retrieved_contexts=[
                "银行承兑汇票的付款期限最长不得超过6个月。",
                "钢材价格以我的钢铁网挂牌价为基准。",
            ],
            reference="银行承兑汇票的付款期限最长不得超过6个月，根据《票据法》第19-44条。",
        )
        dataset = EvaluationDataset(samples=[sample])
        result = ragas_evaluate(
            dataset=dataset,
            metrics=[ContextPrecision(llm=llm)],
        )
        score = result["context_precision"]
        # 适配 Ragas 可能返回 list 或 float
        if isinstance(score, list):
            score = score[0] if score else 0.0
        assert 0.0 <= score <= 1.0, f"context_precision 超出范围: {score}"
        print(f"\n  冒烟测试 context_precision: {score:.4f}")

    def test_retrieval_comparison_report(self):
        """Ragas 评测对比：Chroma-Only vs BM25+RRF+Rerank。"""
        data = load_eval_data()
        llm = _create_judge_llm()

        from app.core.config import settings
        from app.rag.engine import rag_engine

        queries = [item["query"] for item in data]
        references = [item["ground_truth"] for item in data]

        # ── 分别检索 ──
        chroma_contexts: list[list[str]] = []
        upgraded_contexts: list[list[str]] = []
        for query in queries:
            chroma_contexts.append(run_chroma_only_retrieval(query))
            upgraded_contexts.append(run_upgraded_retrieval(query))

        # ── 构建数据集 ──
        chroma_dataset = _build_dataset(queries, references, chroma_contexts)
        upgraded_dataset = _build_dataset(queries, references, upgraded_contexts)

        # ── 运行 Ragas 评估 ──
        print("\n" + "=" * 80)
        print(f"Ragas 检索质量对比: Chroma-Only vs BM25+RRF+{settings.qwen_rank_model}")
        print(f"KB chunks: {len(rag_engine._bm25_retriever._documents)} | 评测样本: {len(data)}")
        print(f"LLM Judge: {settings.model}")
        print("=" * 80)

        metrics = [ContextPrecision(llm=llm), ContextRecall(llm=llm)]

        print("\n[1/2] 评估 Chroma-Only ...")
        chroma_result = ragas_evaluate(
            dataset=chroma_dataset,
            metrics=metrics,
        )

        print("\n[2/2] 评估 Upgraded Pipeline ...")
        upgraded_result = ragas_evaluate(
            dataset=upgraded_dataset,
            metrics=metrics,
        )

        # ── 输出报告 ──
        def _unwrap(v):
            return v[0] if isinstance(v, list) and v else v

        chroma_cp = _unwrap(chroma_result["context_precision"])
        chroma_cr = _unwrap(chroma_result["context_recall"])
        upgraded_cp = _unwrap(upgraded_result["context_precision"])
        upgraded_cr = _unwrap(upgraded_result["context_recall"])

        print(f"\n{'─' * 60}")
        print(f"Ragas 评估结果汇总 (n={len(data)}):")
        print(f"  {'指标':<25} {'Chroma-Only':<15} {'Upgraded':<15} {'改善':<10}")
        print(f"  {'─' * 60}")
        print(f"  {'context_precision':<25} {chroma_cp:<15.4f} {upgraded_cp:<15.4f} {upgraded_cp - chroma_cp:+.4f}")
        print(f"  {'context_recall':<25} {chroma_cr:<15.4f} {upgraded_cr:<15.4f} {upgraded_cr - chroma_cr:+.4f}")

        # ── 逐样本详情 ──
        print(f"\n{'─' * 60}")
        print("逐样本详情:")
        for i, item in enumerate(data):
            print(f"\n  样本 {i+1} [{item['clause_type']}]: {item['query'][:50]}...")
            print(f"    Chroma contexts:    {len(chroma_contexts[i])} 条")
            print(f"    Upgraded contexts:  {len(upgraded_contexts[i])} 条")

        print(f"\n{'=' * 80}")

        # ── 验收断言 ──
        # 升级后 context_precision 不应显著低于 Chroma-only
        assert upgraded_cp >= chroma_cp * 0.9, (
            f"升级后 context_precision ({upgraded_cp:.4f}) 显著低于 Chroma-only "
            f"({chroma_cp:.4f})，降幅超过 10%"
        )
        # 升级后 context_recall 不应显著低于 Chroma-only
        assert upgraded_cr >= chroma_cr * 0.9, (
            f"升级后 context_recall ({upgraded_cr:.4f}) 显著低于 Chroma-only "
            f"({chroma_cr:.4f})，降幅超过 10%"
        )

        # ── 同时跑简化 MRR/Hit@3 作为参考 ──
        simple = self._collect_simple_metrics(data, chroma_contexts, upgraded_contexts)

        # ── 写入结果文档 ──
        self._write_results_report(data, {
            "chroma_cp": chroma_cp, "chroma_cr": chroma_cr,
            "upgraded_cp": upgraded_cp, "upgraded_cr": upgraded_cr,
            "chroma_mrr": simple["chroma_mrr"], "chroma_hits": simple["chroma_hits"],
            "upgraded_mrr": simple["upgraded_mrr"], "upgraded_hits": simple["upgraded_hits"],
        })

    def _collect_simple_metrics(self, data, chroma_contexts, upgraded_contexts) -> dict:
        """收集简化 MRR/Hit@3 指标（子串匹配），返回 dict 供结果文档使用。"""
        from app.core.config import settings

        chroma_mrr = 0.0
        chroma_hits = 0
        upgraded_mrr = 0.0
        upgraded_hits = 0
        n = len(data)

        for item, c_ctxs, u_ctxs in zip(data, chroma_contexts, upgraded_contexts):
            ref_key = item["reference"][:15]

            for rank, ctx in enumerate(c_ctxs, 1):
                if ref_key in ctx:
                    chroma_mrr += 1.0 / rank
                    break
            for ctx in c_ctxs[:3]:
                if ref_key in ctx:
                    chroma_hits += 1
                    break

            for rank, ctx in enumerate(u_ctxs, 1):
                if ref_key in ctx:
                    upgraded_mrr += 1.0 / rank
                    break
            for ctx in u_ctxs[:3]:
                if ref_key in ctx:
                    upgraded_hits += 1
                    break

        print(f"\n补充 — 简化 MRR/Hit@3 (reference[:15] 子串匹配):")
        print(f"  Chroma-Only:  MRR={chroma_mrr/n:.3f}  Hit@3={chroma_hits}/{n}")
        print(f"  Upgraded:     MRR={upgraded_mrr/n:.3f}  Hit@3={upgraded_hits}/{n}")
        print(f"  ({settings.qwen_rank_model})")

        return {
            "chroma_mrr": chroma_mrr, "chroma_hits": chroma_hits,
            "upgraded_mrr": upgraded_mrr, "upgraded_hits": upgraded_hits,
        }

    def _write_results_report(self, data, scores: dict) -> None:
        """将本次评测结果写入 markdown 文件，方便查看和对比。"""
        from datetime import datetime
        from app.core.config import settings
        from app.rag.engine import rag_engine

        n = len(data)
        n_chunks = len(rag_engine._bm25_retriever._documents)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        chroma_cp = scores["chroma_cp"]
        chroma_cr = scores["chroma_cr"]
        upgraded_cp = scores["upgraded_cp"]
        upgraded_cr = scores["upgraded_cr"]
        chroma_mrr = scores["chroma_mrr"]
        chroma_hits = scores["chroma_hits"]
        upgraded_mrr = scores["upgraded_mrr"]
        upgraded_hits = scores["upgraded_hits"]

        lines: list[str] = []
        lines.append("# Ragas 检索质量评估结果\n")
        lines.append(f"**评测时间：** {now}  ")
        lines.append(f"**LLM Judge：** {settings.model}  ")
        lines.append(f"**Reranker：** {settings.qwen_rank_model}  ")
        lines.append(f"**KB：** {n_chunks} chunks | 评测样本：{n} 条  \n")

        lines.append("## Ragas 指标\n")
        lines.append("| 指标 | Chroma-Only | Upgraded | 改善 |")
        lines.append("|---|---|---|---|")
        lines.append(f"| context_precision | {chroma_cp:.4f} | {upgraded_cp:.4f} | {upgraded_cp - chroma_cp:+.4f} |")
        lines.append(f"| context_recall | {chroma_cr:.4f} | {upgraded_cr:.4f} | {upgraded_cr - chroma_cr:+.4f} |\n")

        lines.append("## 简化 MRR/Hit@3\n")
        lines.append("| 指标 | Chroma-Only | Upgraded |")
        lines.append("|---|---|")
        lines.append(f"| MRR | {chroma_mrr/n:.3f} | {upgraded_mrr/n:.3f} |")
        lines.append(f"| Hit@3 | {chroma_hits}/{n} ({100*chroma_hits/n:.1f}%) | {upgraded_hits}/{n} ({100*upgraded_hits/n:.1f}%) |\n")

        lines.append("## 逐样本\n")
        lines.append("| # | 条款类型 | 查询摘要 | Chroma | Upgraded |")
        lines.append("|---|---|---|---|---|")
        for i, item in enumerate(data):
            query_short = item["query"][:45].replace("|", "/")
            lines.append(f"| {i+1} | {item['clause_type']} | {query_short}... | 3 条 | 3 条 |")

        lines.append("")

        RESULTS_REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
        print(f"\n结果文档已写入: {RESULTS_REPORT_PATH}")
