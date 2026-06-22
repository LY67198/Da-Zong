"""审查清单 Pydantic 模型 — 多角色审查清单项的数据结构。"""

from pydantic import BaseModel, Field
from enum import Enum
from typing import Optional


class Role(str, Enum):
    """用户角色枚举。"""
    LEGAL = "legal"
    PROCUREMENT = "procurement"
    FINANCE = "finance"


class ChecklistStatus(str, Enum):
    """清单项复核状态枚举。"""
    PENDING = "待确认"
    CONFIRMED = "已确认"
    NEED_MODIFY = "需修改"
    NOT_APPLICABLE = "不适用"


class ChecklistItemResponse(BaseModel):
    """审查清单项响应体 — 单个角色待确认事项。"""
    id: str = Field(..., description="清单项唯一标识")
    role: Role = Field(..., description="所属角色")
    item: str = Field(..., description="审查事项描述")
    related_clause_id: Optional[str] = Field(None, description="关联的条款 ID")
    risk_level: Optional[str] = Field(None, description="关联的风险等级")
    action_required: str = Field("", description="建议行动")
    status: ChecklistStatus = Field(ChecklistStatus.PENDING, description="当前复核状态")


class ChecklistItemUpdate(BaseModel):
    """清单项复核更新请求体。"""
    status: ChecklistStatus = Field(..., description="更新后的复核状态")
    reviewer_id: str = Field(..., description="复核人 ID")
    note: Optional[str] = Field(None, description="复核备注")


class RoleChecklistResponse(BaseModel):
    """按角色分组的审查清单响应体。"""
    contract_id: str = Field(..., description="所属合同 ID")
    role: Role = Field(..., description="角色")
    items: list[ChecklistItemResponse] = Field(default_factory=list, description="该角色的清单项列表")
