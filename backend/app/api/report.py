"""报告 API 路由 — 异步报告生成、状态查询和文件下载。"""

import asyncio
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.schemas.report import ReportCreate, ReportTaskResponse
from app.services.report_service import report_service
from app.mock.data import store

router = APIRouter(tags=["report"])


@router.post("/api/contracts/{contract_id}/reports", response_model=ReportTaskResponse, status_code=202)
async def create_report(contract_id: str, data: ReportCreate) -> ReportTaskResponse:
    """创建报告生成任务（异步），返回任务 ID 和状态。

    后台异步生成报告文件，通过 GET /api/reports/{id} 查询进度，
    完成后通过 GET /api/reports/{id}/download 下载。

    Args:
        contract_id: 合同唯一标识
        data: 包含 format 和 generated_by 的请求体
    """
    contract = await store.get("contracts", contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="合同不存在")

    task = await report_service.create_report_task(contract_id, data.format, data.generated_by)
    asyncio.create_task(report_service.generate_report(task.id))
    return task


@router.get("/api/reports")
async def list_all_reports(
    limit: int = 20,
    offset: int = 0,
    status: Optional[str] = None,
    contract_id: Optional[str] = None,
) -> dict:
    """获取全局报告聚合数据（报告仪表盘）。

    可选查询参数：
    - limit/offset: 分页
    - status: 按状态筛选（已完成/处理中/失败）
    - contract_id: 按合同 ID 筛选

    Returns:
        {"stats": {...}, "items": [...]}
    """
    return await report_service.get_all_reports(
        limit=limit,
        offset=offset,
        status_filter=status,
        contract_id_filter=contract_id,
    )


@router.get("/api/reports/{task_id}", response_model=ReportTaskResponse)
async def get_report_task(task_id: str) -> ReportTaskResponse:
    """查询报告任务状态。

    Args:
        task_id: 报告任务唯一标识
    """
    task = await report_service.get_report_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="报告任务不存在")
    return task


@router.get("/api/reports/{task_id}/download")
async def download_report(task_id: str) -> FileResponse:
    """下载已生成的报告文件。

    仅当任务状态为"已完成"时可下载。

    Args:
        task_id: 报告任务唯一标识
    """
    task = await report_service.get_report_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="报告任务不存在")
    if task.status.value != "已完成":
        raise HTTPException(status_code=400, detail=f"报告尚未生成完成，当前状态：{task.status.value}")
    if not task.file_path:
        raise HTTPException(status_code=500, detail="报告文件路径缺失")

    filename = f"合同审查报告.{task.format.value}"
    media_type = (
        "text/markdown" if task.format.value == "md"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    return FileResponse(
        path=task.file_path,
        media_type=media_type,
        filename=filename,
    )


@router.get("/api/contracts/{contract_id}/reports", response_model=list[ReportTaskResponse])
async def get_contract_reports(contract_id: str) -> list[ReportTaskResponse]:
    """查询合同的所有报告生成记录。

    Args:
        contract_id: 合同唯一标识
    """
    return await report_service.get_contract_reports(contract_id)
