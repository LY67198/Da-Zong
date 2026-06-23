"""审计日志数据模型 — 审查操作的可追溯记录。

记录人工复核和关键机器动作，只追加不修改不删除，
支持按合同、实体类型、事件类型、操作人等维度筛选。
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class AuditEventType(str, Enum):
    """审计事件类型枚举。"""
    TASK_CREATED = "task_created"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    REVIEW_RESULT_UPDATED = "review_result_updated"
    CHECKLIST_UPDATED = "checklist_updated"
    REPORT_GENERATED = "report_generated"
    CONTRACT_DELETED = "contract_deleted"
    KNOWLEDGE_DOCUMENT_DELETED = "knowledge_document_deleted"


class AuditLog(BaseModel):
    """审计日志条目。"""
    id: str = Field(..., description="日志唯一标识 audit-{hex}")
    event_type: AuditEventType = Field(..., description="事件类型")
    entity_type: str = Field(..., description="关联实体类型: review_task/review_result/checklist/report")
    entity_id: str = Field(..., description="关联实体 ID")
    contract_id: Optional[str] = Field(None, description="所属合同 ID，方便按合同维度查询")
    actor_id: str = Field(..., description="操作人 ID，机器操作为 system")
    old_value: Optional[dict] = Field(None, description="变更前的值")
    new_value: Optional[dict] = Field(None, description="变更后的值")
    note: Optional[str] = Field(None, description="备注")
    created_at: str = Field("", description="记录时间 ISO 8601")
