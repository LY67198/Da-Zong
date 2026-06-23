"""DashScope 重排序模块 — 对 RRF 融合后的候选集进行语义精排。

使用 DashScope TextReRank API (qwen3-vl-rerank)，复用现有千问 API Key。
失败时优雅降级回退 Chroma 原始排序。
"""

import logging
from http import HTTPStatus
from typing import Optional

import dashscope
from dashscope import TextReRank

from app.core.config import settings
from app.rag.fusion import RetrievalHit

logger = logging.getLogger("rag")


class DashScopeReranker:
    """DashScope TextReRank API 封装 — 对候选文档列表进行语义重排序。

    使用 qwen3-vl-rerank 模型，输入 query + 候选文档文本列表，
    返回按 relevance_score 降序排列的候选子集。
    """

    def __init__(self, model: str = "") -> None:
        """初始化重排序器。

        Args:
            model: DashScope 重排序模型名称，默认从 settings.qwen_rank_model 读取
        """
        self._model = model or settings.qwen_rank_model
        self._api_key: Optional[str] = settings.qwen_api_key

    @property
    def is_ready(self) -> bool:
        """API Key 已配置即视为可用。"""
        return bool(self._api_key)

    def rerank(
        self, query: str, candidates: list[RetrievalHit], top_n: int = 3
    ) -> list[RetrievalHit]:
        """对候选文档进行语义重排序。

        Args:
            query: 查询文本（条款原文）
            candidates: 候选 RetrievalHit 列表（来自 RRF 融合输出）
            top_n: 返回数量上限

        Returns:
            重排序后取前 top_n 的 RetrievalHit 列表
        """
        if not candidates:
            return []

        if len(candidates) <= top_n:
            return candidates

        try:
            return self._call_rerank_api(query, candidates, top_n)
        except Exception as exc:
            logger.warning(
                "DashScope rerank 调用失败，回退到 Chroma 原始排序 top_n=%d: %s",
                top_n, exc,
            )
            # RRF 融合结果无 Reranker 时质量不稳定，回退到纯 Chroma 排序
            return candidates[:top_n]

    def _call_rerank_api(
        self, query: str, candidates: list[RetrievalHit], top_n: int
    ) -> list[RetrievalHit]:
        """调用 DashScope TextReRank API。

        Args:
            query: 查询文本
            candidates: 候选列表
            top_n: 返回数量上限

        Returns:
            重排序后的 RetrievalHit 列表
        """
        documents = [hit.chunk_text for hit in candidates]

        resp = TextReRank.call(
            model=self._model,
            api_key=self._api_key,
            query=query,
            documents=documents,
            top_n=top_n,
            return_documents=False,
        )

        if resp.status_code != HTTPStatus.OK:
            raise RuntimeError(
                f"DashScope rerank API 返回错误: code={resp.status_code} "
                f"message={resp.message}"
            )

        # resp.output.results: [{index: int, document: ..., relevance_score: float}]
        reranked: list[RetrievalHit] = []
        for item in resp.output.results:
            idx = item.get("index", 0)
            relevance = item.get("relevance_score", 0.0)
            if 0 <= idx < len(candidates):
                hit = candidates[idx]
                hit.score = round(relevance, 4)
                reranked.append(hit)

        return reranked
