"""条款 Pydantic 模型 — 合同拆分后的段落级条款数据结构。"""

from pydantic import BaseModel, Field
from enum import Enum


class ClauseType(str, Enum):
    """条款类型枚举 — 10 类大宗商品交易合同常见条款分类。"""
    SUBJECT_QUALIFICATION = "主体与资质"
    SUBJECT_QUANTITY = "标的与数量"
    PRICE_SETTLEMENT = "价格与结算"
    DELIVERY_ACCEPTANCE = "交付与验收"
    QUALITY_BREACH = "质量与违约"
    INVOICE_TAX = "发票与税务"
    GUARANTEE_DEPOSIT = "担保与保证金"
    DISPUTE_RESOLUTION = "争议解决"
    FORCE_MAJEURE = "不可抗力"
    OTHER = "其他"


class ClauseResponse(BaseModel):
    """条款响应体 — 拆分后单个段落条款的完整信息。"""
    id: str = Field(..., description="条款唯一标识")
    contract_id: str = Field(..., description="所属合同 ID")
    clause_no: int = Field(..., description="条款序号（从 1 开始）")
    clause_type: ClauseType = Field(..., description="条款类型")
    original_text: str = Field(..., description="条款原文")
    start_position: int = Field(0, description="在合同原文中的起始字符位置")
    end_position: int = Field(0, description="在合同原文中的结束字符位置")


class ClauseTypeUpdate(BaseModel):
    """修改条款类型请求体。"""
    clause_type: ClauseType = Field(..., description="修改后的条款类型")
