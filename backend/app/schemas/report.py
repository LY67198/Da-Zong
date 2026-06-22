"""报告导出数据模型 — 异步报告生成任务的数据结构。"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ReportFormat(str, Enum):
    """报告格式枚举。"""
    MARKDOWN = "md"
    DOCX = "docx"


class ReportStatus(str, Enum):
    """报告任务状态枚举。"""
    PROCESSING = "处理中"
    COMPLETED = "已完成"
    FAILED = "失败"


class ReportCreate(BaseModel):
    """创建报告生成任务的请求体。"""
    format: ReportFormat = Field(..., description="报告格式：md 或 docx")
    generated_by: str = Field(..., description="操作人 ID")


class ReportTaskResponse(BaseModel):
    """报告任务响应体。"""
    id: str = Field(..., description="报告任务唯一标识 rpt-{hex}")
    contract_id: str = Field(..., description="关联合同 ID")
    format: ReportFormat = Field(..., description="报告格式")
    status: ReportStatus = Field(..., description="任务状态")
    file_path: Optional[str] = Field(None, description="生成后的文件路径")
    error_message: Optional[str] = Field(None, description="失败原因")
    generated_by: str = Field(..., description="操作人 ID")
    created_at: str = Field("", description="创建时间 ISO 8601")
    updated_at: str = Field("", description="最后更新时间 ISO 8601")
