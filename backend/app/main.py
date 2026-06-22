"""大宗商品交易合同风险审查系统 — FastAPI 应用入口。

Week 1 MVP: 合同录入、条款拆分、SSE 流式风险审查。
"""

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
from app.rag.engine import rag_engine


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """应用生命周期管理：启动时初始化种子数据和 RAG 引擎。"""
    # startup: 填充 demo 数据，初始化 RAG（Week 2 就绪）
    seed_demo_data()
    rag_engine.initialize()
    yield
    # shutdown: 暂无清理逻辑


app = FastAPI(
    title="大宗商品交易合同风险审查系统",
    version="0.1.0",
    description="MVP - Week 1: contract parsing, clause splitting, risk review with SSE streaming",
    lifespan=lifespan,
)

# CORS 中间件：允许 Vite 开发服务器跨域访问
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
    """健康检查端点，返回服务状态和版本号。"""
    return {"status": "ok", "version": "0.1.0"}
