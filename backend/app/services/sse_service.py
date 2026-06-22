"""SSE (Server-Sent Events) 事件管理器。

为每个审查任务维护一个内存中的 asyncio.Queue，后端通过 Queue 推送事件，
前端通过 EventSource 订阅 SSE 端点实时接收审查进度。
"""

import asyncio
import json
from typing import AsyncGenerator


class SSEManager:
    """SSE 事件管理器 — 基于 asyncio.Queue 的发布/订阅模型。

    每个审查任务 (task_id) 对应一个独立的队列：
    - create_queue: 审查任务开始时创建
    - subscribe: 前端连接 SSE 端点时开始消费
    - publish: 后端审查进度推进时推送事件
    - remove_queue: 连接断开或任务完成后清理

    30 秒无消息时自动发送 heartbeat 保活。
    """

    def __init__(self) -> None:
        """初始化队列字典。"""
        self._queues: dict[str, asyncio.Queue[str]] = {}

    def create_queue(self, task_id: str) -> None:
        """为指定审查任务创建事件队列。

        Args:
            task_id: 审查任务 ID
        """
        self._queues[task_id] = asyncio.Queue()

    def remove_queue(self, task_id: str) -> None:
        """移除指定任务的事件队列（连接断开或任务结束后调用）。

        Args:
            task_id: 审查任务 ID
        """
        self._queues.pop(task_id, None)

    async def publish(self, task_id: str, event: str, data: dict) -> None:
        """向指定队列推送一条 SSE 格式事件。

        Args:
            task_id: 审查任务 ID
            event: SSE 事件类型（如 clause_started, clause_completed, task_completed）
            data: 事件负载字典，自动序列化为 JSON
        """
        queue = self._queues.get(task_id)
        if queue:
            payload = json.dumps(data, ensure_ascii=False)
            await queue.put(f"event: {event}\ndata: {payload}\n\n")

    async def publish_raw(self, task_id: str, message: str) -> None:
        """推送原始 SSE 字符串（用于自定义格式事件）。

        Args:
            task_id: 审查任务 ID
            message: 原始 SSE 格式字符串
        """
        queue = self._queues.get(task_id)
        if queue:
            await queue.put(message)

    async def subscribe(self, task_id: str) -> AsyncGenerator[str, None]:
        """SSE 订阅异步生成器 — 供 FastAPI StreamingResponse 使用。

        每 30 秒超时后发送 heartbeat 注释行，前端可据此检测连接存活。
        如果队列不存在则立即返回失败事件。

        Args:
            task_id: 审查任务 ID

        Yields:
            SSE 格式的事件字符串
        """
        queue = self._queues.get(task_id)
        if not queue:
            yield f"event: task_failed\ndata: {json.dumps({'error': 'task not found'})}\n\n"
            return
        while True:
            try:
                message = await asyncio.wait_for(queue.get(), timeout=30)
                yield message
            except asyncio.TimeoutError:
                # 30 秒无事件：发送 heartbeat 保持连接
                yield ": heartbeat\n\n"


# 全局 SSE 管理器单例
sse_manager = SSEManager()
