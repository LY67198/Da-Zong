"""大宗商品交易合同风险审查系统 — FastAPI 应用入口。"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.contracts import router as contracts_router
from app.api.review import router as review_router
from app.api.knowledge import router as knowledge_router
from app.api.audit import router as audit_router
from app.api.report import router as report_router
from app.mock.seed import seed_demo_data
from app.mock.data import store
from app.rag.engine import rag_engine
from app.services.review_service import recover_orphaned_tasks


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """应用生命周期管理：加载 mock 数据、初始化种子数据、RAG 引擎和孤儿任务恢复。"""
    # startup: 加载所有 JSON 到内存 → 填充 demo 数据 → 初始化 RAG → 恢复孤儿任务
    await store.load_all()
    await seed_demo_data()
    rag_engine.initialize()
    orphan_count = await recover_orphaned_tasks()
    if orphan_count > 0:
        logging.getLogger("uvicorn").warning(
            f"恢复 {orphan_count} 个孤儿审查任务（已标记为失败）"
        )
    yield
    # shutdown: 刷盘所有脏表
    await store.flush_all()


app = FastAPI(
    title="大宗商品交易合同风险审查系统",
    version="0.1.0",
    description="MVP - contract parsing, clause splitting, risk review with SSE streaming",
    lifespan=lifespan,
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册各模块路由
app.include_router(contracts_router)
app.include_router(review_router)
app.include_router(knowledge_router)
app.include_router(audit_router)
app.include_router(report_router)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """健康检查端点。"""
    return {"status": "ok", "version": "0.1.0"}
