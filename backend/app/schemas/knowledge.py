"""知识库 schema 定义。"""

from pydantic import BaseModel, Field
from enum import Enum
from typing import Optional


class KnowledgeSourceType(str, Enum):
    """知识文档来源类型枚举。"""
    REGULATION = "法规"
    ENTERPRISE = "企业合同知识库"
    INDUSTRY_CASE = "行业案例"
    INDUSTRY_GUIDE = "行业指引"
    STANDARD = "标准"


class KnowledgeDocumentCreate(BaseModel):
    """创建知识文档请求体。"""
    title: str = Field(..., description="文档标题")
    source_type: KnowledgeSourceType = Field(..., description="来源类型")
    effective_date: Optional[str] = Field(None, description="生效日期")
    scope: Optional[str] = Field(None, description="适用范围")
    description: Optional[str] = Field(None, description="文档描述")
    raw_text: Optional[str] = Field(None, description="粘贴文本场景，创建时直接附带正文")


class KnowledgeDocumentResponse(BaseModel):
    """知识文档响应模型。"""
    id: str = Field(..., description="文档唯一标识")
    title: str = Field(..., description="文档标题")
    source_type: KnowledgeSourceType = Field(..., description="来源类型")
    effective_date: Optional[str] = Field(None, description="生效日期")
    scope: Optional[str] = Field(None, description="适用范围")
    description: Optional[str] = Field(None, description="文档描述")
    indexed: bool = Field(False, description="是否已索引")
    chunk_count: int = Field(0, description="分块数量")
    has_file: bool = Field(False, description="是否有文件内容（raw_text 非空）")
    created_at: str = Field("", description="创建时间")


class KnowledgeDocumentContent(BaseModel):
    """知识文档正文响应。"""
    doc_id: str = Field(..., description="文档唯一标识")
    title: str = Field(..., description="文档标题")
    raw_text: str = Field(..., description="文档完整正文")


class KnowledgeChunk(BaseModel):
    """知识文档分块模型。"""
    chunk_id: str = Field(..., description="分块唯一标识")
    document_id: str = Field(..., description="所属文档标识")
    source_type: str = Field(..., description="来源类型")
    source_title: str = Field(..., description="来源标题")
    chunk_text: str = Field(..., description="分块文本内容")
    metadata: dict = Field(default_factory=dict, description="元数据")
