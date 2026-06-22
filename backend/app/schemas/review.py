"""审查结果 Pydantic 模型 — 风险审查任务和审查结果的数据结构。"""

from pydantic import BaseModel, Field
from enum import Enum
from typing import Optional


class RiskLevel(str, Enum):
    """风险等级枚举。"""
    HIGH = "高"
    MEDIUM = "中"
    LOW = "低"
    NONE = "无明显风险"


class ReviewTaskStatus(str, Enum):
    """审查任务状态枚举（生命周期）。"""
    PENDING = "待开始"
    RUNNING = "审查中"
    COMPLETED = "已完成"
    FAILED = "失败"


class EvidenceSource(BaseModel):
    """审查依据/证据来源 — RAG 检索返回的知识库片段引用。"""
    source_type: str = Field(..., description="来源类型：法规/企业合同知识库/行业案例")
    source_title: str = Field(..., description="来源文档标题")
    evidence_summary: str = Field(..., description="证据摘要/引文片段")
    similarity: float = Field(0.0, description="向量相似度（0-1）")
    chunk_id: Optional[str] = Field(None, description="知识库分块 ID，可追溯定位")


class RoleChecklistRef(BaseModel):
    """角色审查清单关联项 — 按法务/采购/财务分类的待确认事项列表。"""
    legal: list[str] = Field(default_factory=list, description="法务侧待确认事项")
    procurement: list[str] = Field(default_factory=list, description="采购侧待确认事项")
    finance: list[str] = Field(default_factory=list, description="财务侧待确认事项")


class ReviewResultResponse(BaseModel):
    """单条条款的审查结果响应体。"""
    id: str = Field(..., description="审查结果唯一标识")
    task_id: str = Field(..., description="所属审查任务 ID")
    contract_id: str = Field(..., description="所属合同 ID")
    clause_id: str = Field(..., description="对应条款 ID")
    clause_type: str = Field(..., description="条款类型")
    risk_level: RiskLevel = Field(..., description="风险等级")
    risk_type: str = Field("", description="风险类型名称")
    issue_summary: str = Field("", description="问题说明")
    compliance_basis: list[EvidenceSource] = Field(default_factory=list, description="合规依据/证据列表")
    suggestion: str = Field("", description="修改建议")
    suggested_text: str = Field("", description="建议改写文本")
    role_checklist: RoleChecklistRef = Field(default_factory=RoleChecklistRef, description="关联的角色审查清单")
    need_human_review: bool = Field(True, description="是否需要人工复核")
    human_status: Optional[str] = Field(None, description="人工复核状态：已确认/误报/需修改/已修改")
    created_at: str = Field("", description="创建时间 (ISO 8601)")


class ReviewTaskResponse(BaseModel):
    """审查任务响应体。"""
    id: str = Field(..., description="任务唯一标识")
    contract_id: str = Field(..., description="所属合同 ID")
    status: ReviewTaskStatus = Field(..., description="任务状态")
    total_clauses: int = Field(0, description="需审查条款总数")
    completed_clauses: int = Field(0, description="已完成审查条款数")
    high_risk_count: int = Field(0, description="高风险条款数")
    medium_risk_count: int = Field(0, description="中风险条款数")
    low_risk_count: int = Field(0, description="低风险条款数")
    created_at: str = Field("", description="创建时间 (ISO 8601)")
    updated_at: str = Field("", description="最后更新时间 (ISO 8601)")


class ReviewResultUpdate(BaseModel):
    """人工复核更新请求体。"""
    human_status: str = Field(..., description="人工复核标记：已确认/误报/需修改/已修改")
    reviewer_id: str = Field(..., description="复核人 ID")
    note: Optional[str] = Field(None, description="复核备注")


class SSEEvent(BaseModel):
    """SSE 事件结构（供内部序列化使用）。"""
    event: str = Field(..., description="事件类型名称")
    data: dict = Field(..., description="事件负载数据")
