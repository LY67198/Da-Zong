"""审计日志 API 路由 — 查询审查操作的追溯记录。"""

from typing import Optional

from fastapi import APIRouter, Query

from app.schemas.audit import AuditLog
from app.services.audit_service import audit_service

router = APIRouter(tags=["audit"])


@router.get("/api/audit-logs", response_model=list[AuditLog])
async def get_audit_logs(
    contract_id: Optional[str] = Query(None, description="按合同 ID 筛选"),
    entity_type: Optional[str] = Query(None, description="按实体类型筛选：review_task/review_result/checklist/report"),
    event_type: Optional[str] = Query(None, description="按事件类型筛选"),
    actor_id: Optional[str] = Query(None, description="按操作人 ID 筛选"),
    limit: int = Query(50, ge=1, le=200, description="返回条数上限"),
    offset: int = Query(0, ge=0, description="跳过条数"),
) -> list[AuditLog]:
    """查询审计日志，支持按合同、实体类型、事件类型、操作人多维筛选。"""
    return await audit_service.get_logs(
        contract_id=contract_id,
        entity_type=entity_type,
        event_type=event_type,
        actor_id=actor_id,
        limit=limit,
        offset=offset,
    )
