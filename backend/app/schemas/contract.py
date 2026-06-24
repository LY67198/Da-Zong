"""合同 Pydantic 模型 — 请求/响应的数据结构定义。"""

from pydantic import BaseModel, Field
from enum import Enum
from typing import Optional


class CommodityType(str, Enum):
    """大宗商品品类枚举。"""
    COAL = "煤炭"
    STEEL = "钢材"
    NONFERROUS = "有色金属"
    CHEMICAL = "化工品"
    IRON_ORE = "铁矿"
    AGRICULTURAL = "农产品"
    OTHER = "其他"


class ContractType(str, Enum):
    """合同类型枚举。"""
    PURCHASE = "采购合同"
    SALE = "销售合同"
    STORAGE = "仓储合同"
    TRANSPORT = "运输合同"
    OTHER = "其他"


class ContractStatus(str, Enum):
    """合同处理状态枚举（生命周期）。"""
    PENDING_PARSE = "待解析"
    PARSED = "已解析"
    REVIEWING = "审查中"
    REVIEWED = "审查完成"
    VERIFIED = "复核完成"
    FAILED = "审查失败"


class ContractCreate(BaseModel):
    """创建合同请求体。"""
    title: str = Field(..., description="合同名称")
    commodity_type: CommodityType = Field(..., description="商品品类")
    contract_type: ContractType = Field(..., description="合同类型")
    counterparty: str = Field(..., description="合同相对方")


class ContractUpdate(BaseModel):
    """更新合同请求体（所有字段可选）。"""
    title: Optional[str] = None
    commodity_type: Optional[CommodityType] = None
    contract_type: Optional[ContractType] = None
    counterparty: Optional[str] = None
    raw_text: Optional[str] = None
    status: Optional[ContractStatus] = None


class ContractResponse(BaseModel):
    """合同详情响应体。"""
    id: str = Field(..., description="合同唯一标识")
    title: str = Field(..., description="合同名称")
    commodity_type: CommodityType = Field(..., description="商品品类")
    contract_type: ContractType = Field(..., description="合同类型")
    counterparty: str = Field(..., description="合同相对方")
    raw_text: Optional[str] = Field(None, description="合同原文（粘贴或上传后填充）")
    status: ContractStatus = Field(..., description="处理状态")
    created_at: str = Field(..., description="创建时间 (ISO 8601)")
    updated_at: str = Field(..., description="最后更新时间 (ISO 8601)")


class ContractListItem(BaseModel):
    """合同列表项响应体（精简视图）。"""
    id: str = Field(..., description="合同唯一标识")
    title: str = Field(..., description="合同名称")
    commodity_type: CommodityType = Field(..., description="商品品类")
    contract_type: ContractType = Field(..., description="合同类型")
    counterparty: str = Field(..., description="合同相对方")
    status: ContractStatus = Field(..., description="处理状态")
    risk_count: int = Field(0, description="已识别风险数量")
    created_at: str = Field(..., description="创建时间 (ISO 8601)")


class ContractTextInput(BaseModel):
    """粘贴合同文本请求体。"""
    text: str = Field(..., description="粘贴的合同全文")
