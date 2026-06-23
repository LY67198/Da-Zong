"""审查 API 路由 — 审查任务创建、SSE 流式订阅、审查结果查询和人工复核。"""

import asyncio
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.schemas.review import ReviewTaskResponse, ReviewResultResponse, ReviewResultUpdate
from app.schemas.checklist import ChecklistItemResponse, ChecklistItemUpdate
from app.services import review_service
from app.services.sse_service import sse_manager

router = APIRouter(tags=["review"])


@router.post("/api/contracts/{contract_id}/review-tasks", response_model=ReviewTaskResponse, status_code=201)
async def create_review_task(contract_id: str) -> ReviewTaskResponse:
    """为合同创建审查任务，启动后台异步审查并返回任务信息。

    创建后自动启动 SSE 事件队列，后台执行逐条条款的风险匹配，
    前端通过 /events 端点实时获取审查进度。

    Args:
        contract_id: 合同唯一标识
    """
    # 检查是否已有活跃任务
    active = await review_service.find_active_tasks(contract_id)
    if active:
        raise HTTPException(status_code=409, detail="该合同已有审查任务正在进行中，请等待完成")

    task = await review_service.create_review_task(contract_id)
    if not task:
        raise HTTPException(status_code=404, detail="合同不存在或无条款可审查")

    # 为任务创建 SSE 队列，然后启动后台异步审查
    sse_manager.create_queue(task.id)
    asyncio.create_task(review_service.run_review_task(task.id))

    return task


@router.post("/api/contracts/{contract_id}/review-tasks/ensure", response_model=ReviewTaskResponse, status_code=201)
async def ensure_review_task(contract_id: str) -> ReviewTaskResponse:
    """获取或创建合同的审查任务（幂等端点）。

    如果已有运行中或待处理的审查任务，直接返回现有任务并重建 SSE 队列；
    否则创建新任务并启动审查。前端刷新页面或重连时调用此端点。

    Args:
        contract_id: 合同唯一标识
    """
    # 先查找该合同是否有活跃的审查任务
    existing_tasks = await review_service.find_active_tasks(contract_id)
    if existing_tasks:
        task = existing_tasks[0]
        # 确保 SSE 队列存在（服务器重启后队列丢失）
        if task.id not in sse_manager._queues:
            sse_manager.create_queue(task.id)
            # 如果任务状态是"审查中"但后台任务可能已丢失，重新启动
            if task.status == "审查中":
                asyncio.create_task(review_service.run_review_task(task.id))
        return task

    # 没有活跃任务，创建新任务
    task = await review_service.create_review_task(contract_id)
    if not task:
        raise HTTPException(status_code=404, detail="合同不存在或无条款可审查")

    sse_manager.create_queue(task.id)
    asyncio.create_task(review_service.run_review_task(task.id))
    return task


@router.get("/api/review-tasks/{task_id}", response_model=ReviewTaskResponse)
async def get_review_task(task_id: str) -> ReviewTaskResponse:
    """按 ID 查询审查任务的当前状态和进度。

    Args:
        task_id: 审查任务唯一标识
    """
    task = await review_service.get_review_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="审查任务不存在")
    return task


@router.get("/api/review-tasks/{task_id}/events")
async def stream_review_events(task_id: str) -> StreamingResponse:
    """SSE 端点 — 流式推送审查进度事件。

    订阅时先发送 state_sync 事件（含当前进度和已完成结果），
    确保前端重连后能恢复完整状态。之后正常消费队列事件。

    事件类型包括:
    - state_sync: 连接后的状态同步（当前进度 + 已完成结果列表）
    - task_started: 审查开始，含条款总数
    - clause_started: 开始审查某条款
    - clause_completed: 某条款审查完成，含风险结论
    - task_completed: 全部审查完成，含风险统计

    Args:
        task_id: 审查任务唯一标识
    """
    # 在开始订阅前，先推送当前状态同步事件
    task = await review_service.get_review_task(task_id)
    if task:
        results = await review_service.get_review_results(task.contract_id)
        await sse_manager.publish(task_id, "state_sync", {
            "task_id": task_id,
            "status": task.status,
            "total_clauses": task.total_clauses,
            "completed_clauses": task.completed_clauses,
            "high_risk_count": task.high_risk_count,
            "medium_risk_count": task.medium_risk_count,
            "low_risk_count": task.low_risk_count,
            "results": [r.model_dump(mode="json") for r in results],
        })

    return StreamingResponse(
        sse_manager.subscribe(task_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用 nginx 缓冲
        },
    )


@router.get("/api/contracts/{contract_id}/review-results", response_model=list[ReviewResultResponse])
async def get_review_results(contract_id: str) -> list[ReviewResultResponse]:
    """查询合同的所有条款审查结果。

    Args:
        contract_id: 合同唯一标识
    """
    return await review_service.get_review_results(contract_id)


@router.patch("/api/review-results/{result_id}", response_model=ReviewResultResponse)
async def update_review_result(result_id: str, data: ReviewResultUpdate) -> ReviewResultResponse:
    """更新审查结果的人工复核状态（含角色权限校验）。

    操作人权限不足时返回 403，human_status 无效时返回 400。

    Args:
        result_id: 审查结果唯一标识
        data: 包含 human_status、reviewer_id 和可选 note 的请求体
    """
    if data.human_status not in ("已确认", "误报", "需修改", "已修改"):
        raise HTTPException(status_code=400, detail="无效的 human_status，应为：已确认/误报/需修改/已修改")

    try:
        result = await review_service.update_review_result(
            result_id, data.human_status, data.reviewer_id, data.note,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    if not result:
        raise HTTPException(status_code=404, detail="审查结果不存在")
    return result


@router.get("/api/contracts/{contract_id}/checklists")
async def get_checklists(contract_id: str) -> dict[str, list[ChecklistItemResponse]]:
    """查询合同的多角色审查清单（按 legal/procurement/finance 分组）。

    Args:
        contract_id: 合同唯一标识
    """
    return await review_service.get_checklists(contract_id)


@router.patch("/api/checklists/{item_id}", response_model=ChecklistItemResponse)
async def update_checklist_item(item_id: str, data: ChecklistItemUpdate) -> ChecklistItemResponse:
    """更新审查清单项的复核状态（含角色权限校验）。

    操作人权限不足时返回 403。

    Args:
        item_id: 清单项唯一标识
        data: 包含 status、reviewer_id 和可选 note 的请求体
    """
    try:
        result = await review_service.update_checklist_item(
            item_id, data.status.value, data.reviewer_id, data.note,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    if not result:
        raise HTTPException(status_code=404, detail="清单项不存在")
    return result
