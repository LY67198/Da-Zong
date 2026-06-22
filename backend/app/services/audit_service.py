"""审计日志服务 — 只追加写入的审计追踪层。

在关键操作（审查任务创建/完成/失败、人工复核、报告生成）处
调用 log_event() 追加审计记录，提供按维度筛选的查询接口。
"""

from datetime import datetime
from typing import Optional

from app.mock.data import store
from app.schemas.audit import AuditLog, AuditEventType


class AuditService:
    """审计日志服务 — 只追加写入，不修改不删除。"""

    TABLE = "audit_logs"

    async def log_event(
        self,
        event_type: AuditEventType,
        entity_type: str,
        entity_id: str,
        actor_id: str,
        contract_id: Optional[str] = None,
        old_value: Optional[dict] = None,
        new_value: Optional[dict] = None,
        note: Optional[str] = None,
    ) -> AuditLog:
        """追加一条审计日志记录。

        Args:
            event_type: 事件类型
            entity_type: 关联实体类型
            entity_id: 关联实体 ID
            actor_id: 操作人 ID（机器操作为 "system"）
            contract_id: 可选合同 ID
            old_value: 变更前的值
            new_value: 变更后的值
            note: 可选备注

        Returns:
            创建的审计日志
        """
        item = await store.insert(self.TABLE, {
            "event_type": event_type.value,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "contract_id": contract_id,
            "actor_id": actor_id,
            "old_value": old_value,
            "new_value": new_value,
            "note": note,
            "created_at": datetime.utcnow().isoformat(),
        })
        return AuditLog(**item)

    async def get_logs(
        self,
        contract_id: Optional[str] = None,
        entity_type: Optional[str] = None,
        event_type: Optional[str] = None,
        actor_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditLog]:
        """按条件筛选审计日志。

        所有筛选条件均可选，支持组合查询。

        Args:
            contract_id: 按合同 ID 筛选
            entity_type: 按实体类型筛选
            event_type: 按事件类型筛选
            actor_id: 按操作人筛选
            limit: 返回条数上限
            offset: 跳过条数

        Returns:
            匹配的审计日志列表（按时间倒序）
        """
        items = await store.all(self.TABLE)

        if contract_id:
            items = [i for i in items if i.get("contract_id") == contract_id]
        if entity_type:
            items = [i for i in items if i.get("entity_type") == entity_type]
        if event_type:
            items = [i for i in items if i.get("event_type") == event_type]
        if actor_id:
            items = [i for i in items if i.get("actor_id") == actor_id]

        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        items = items[offset:offset + limit]

        return [AuditLog(**item) for item in items]


# 全局审计服务单例
audit_service = AuditService()
