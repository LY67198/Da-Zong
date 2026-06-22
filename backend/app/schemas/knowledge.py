from pydantic import BaseModel, Field
from enum import Enum
from typing import Optional


class KnowledgeSourceType(str, Enum):
    REGULATION = "法规"
    ENTERPRISE = "企业合同知识库"
    INDUSTRY_CASE = "行业案例"


class KnowledgeDocumentCreate(BaseModel):
    title: str = Field(..., description="文档标题")
    source_type: KnowledgeSourceType
    effective_date: Optional[str] = None
    scope: Optional[str] = None
    description: Optional[str] = None


class KnowledgeDocumentResponse(BaseModel):
    id: str
    title: str
    source_type: KnowledgeSourceType
    effective_date: Optional[str] = None
    scope: Optional[str] = None
    description: Optional[str] = None
    indexed: bool = False
    chunk_count: int = 0
    created_at: str = ""


class KnowledgeChunk(BaseModel):
    chunk_id: str
    document_id: str
    source_type: str
    source_title: str
    chunk_text: str
    metadata: dict = Field(default_factory=dict)
