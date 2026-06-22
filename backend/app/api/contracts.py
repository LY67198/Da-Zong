"""合同 API 路由 — 合同 CRUD、文本录入、文件上传、条款查询。"""

from fastapi import APIRouter, UploadFile, File, HTTPException

from app.schemas.contract import ContractCreate, ContractTextInput, ContractResponse, ContractListItem
from app.schemas.clause import ClauseResponse, ClauseTypeUpdate
from app.services import contract_service

router = APIRouter(prefix="/api/contracts", tags=["contracts"])


@router.post("", response_model=ContractResponse, status_code=201)
async def create_contract(data: ContractCreate) -> ContractResponse:
    """创建新合同。

    请求体包含合同名称、商品品类、合同类型和相对方，
    返回完整合同对象，状态初始为"待解析"。
    """
    return await contract_service.create_contract(data)


@router.get("", response_model=list[ContractListItem])
async def list_contracts() -> list[ContractListItem]:
    """获取合同列表。

    按创建时间倒序排列，每条包含风险数量摘要。
    """
    return await contract_service.list_contracts()


@router.get("/{contract_id}", response_model=ContractResponse)
async def get_contract(contract_id: str) -> ContractResponse:
    """按 ID 查询合同详情。

    Args:
        contract_id: 合同唯一标识
    """
    c = await contract_service.get_contract(contract_id)
    if not c:
        raise HTTPException(status_code=404, detail="合同不存在")
    return c


@router.post("/{contract_id}/text", response_model=ContractResponse)
async def set_contract_text(contract_id: str, data: ContractTextInput) -> ContractResponse:
    """粘贴合同纯文本并触发条款拆分。

    Args:
        contract_id: 合同唯一标识
        data: 包含 text 字段的请求体
    """
    c = await contract_service.get_contract(contract_id)
    if not c:
        raise HTTPException(status_code=404, detail="合同不存在")
    result = await contract_service.set_contract_text(contract_id, data.text)
    if not result:
        raise HTTPException(status_code=500, detail="文本设置失败")
    return result


@router.post("/{contract_id}/upload", response_model=ContractResponse)
async def upload_contract_file(contract_id: str, file: UploadFile = File(...)) -> ContractResponse:
    """上传合同文件（.txt / .docx / .pdf）并触发条款拆分。

    根据文件扩展名选择不同的解析器：
    - .txt: 直接 UTF-8 解码
    - .docx: 使用 python-docx 提取段落文本
    - .pdf: 使用 pypdf 提取页面文本

    Args:
        contract_id: 合同唯一标识
        file: 上传的文件对象
    """
    c = await contract_service.get_contract(contract_id)
    if not c:
        raise HTTPException(status_code=404, detail="合同不存在")

    content = await file.read()

    filename = (file.filename or "").lower()
    if filename.endswith(".txt"):
        text = content.decode("utf-8", errors="replace")
    elif filename.endswith(".docx"):
        try:
            from io import BytesIO
            from docx import Document
            doc = Document(BytesIO(content))
            text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Word文档解析失败: {e}")
    elif filename.endswith(".pdf"):
        try:
            from io import BytesIO
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(content))
            text = "\n".join(
                page.extract_text() or "" for page in reader.pages
            )
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"PDF解析失败: {e}")
    else:
        raise HTTPException(status_code=400, detail="不支持的文件格式，请上传 .txt / .docx / .pdf 文件")

    if not text.strip():
        raise HTTPException(status_code=400, detail="未能从文件中提取到文本内容")

    result = await contract_service.set_contract_text(contract_id, text)
    if not result:
        raise HTTPException(status_code=500, detail="文件处理失败")
    return result


@router.get("/{contract_id}/clauses", response_model=list[ClauseResponse])
async def get_clauses(contract_id: str) -> list[ClauseResponse]:
    """查询合同拆分后的条款列表（按条款序号排序）。

    Args:
        contract_id: 合同唯一标识
    """
    return await contract_service.get_clauses(contract_id)


@router.patch("/clauses/{clause_id}/type", response_model=ClauseResponse)
async def update_clause_type(clause_id: str, data: ClauseTypeUpdate) -> ClauseResponse:
    """修改单条条款的类型分类。

    供人工复核时纠正自动分类错误。

    Args:
        clause_id: 条款唯一标识
        data: 包含修改后的 clause_type
    """
    result = await contract_service.update_clause_type(clause_id, data.clause_type.value)
    if not result:
        raise HTTPException(status_code=404, detail="条款不存在")
    return result


@router.delete("/{contract_id}")
async def delete_contract(contract_id: str) -> dict:
    """级联删除合同及其所有关联数据。

    审计日志保留不删，并记录 contract_deleted 事件。

    Args:
        contract_id: 合同唯一标识
    """
    from app.services.audit_service import audit_service
    from app.schemas.audit import AuditEventType

    contract = await contract_service.get_contract(contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="合同不存在")

    success = await contract_service.delete_contract(contract_id)
    if not success:
        raise HTTPException(status_code=500, detail="删除失败")

    # 审计埋点
    await audit_service.log_event(
        event_type=AuditEventType.CONTRACT_DELETED,
        entity_type="contract",
        entity_id=contract_id,
        actor_id="system",
        contract_id=contract_id,
    )

    return {"deleted": True, "contract_id": contract_id}

