"""Mock JSON 数据持久化层 — MVP 阶段的异步内存缓存 + JSON 文件存储。

数据主存在内存 dict 中，读写均为 O(1) 内存操作。
写操作通过 asyncio.to_thread 异步刷盘，不阻塞事件循环。
"""

import json
import asyncio
import uuid
from pathlib import Path
from datetime import datetime
from typing import Any

from app.core.config import settings


class AsyncMockDataStore:
    """异步 JSON 文件数据存储，内存缓存 + Write-Back 刷盘策略。

    启动时一次性加载所有 JSON 到内存，读操作无锁直接返回，
    写操作修改内存缓存后立即标记脏表，后台异步刷盘。
    """

    def __init__(self) -> None:
        """初始化存储目录和缓存结构。"""
        self._dir: Path = settings.mock_dir
        self._dir.mkdir(parents=True, exist_ok=True)
        self._cache: dict[str, list[dict[str, Any]]] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._dirty: set[str] = set()

    def _lock(self, name: str) -> asyncio.Lock:
        """获取指定表的异步锁（不存在则创建）。"""
        if name not in self._locks:
            self._locks[name] = asyncio.Lock()
        return self._locks[name]

    def _path(self, name: str) -> Path:
        """获取指定表的 JSON 文件路径。"""
        return self._dir / f"{name}.json"

    # ── 生命周期 ──

    async def load_all(self) -> None:
        """一次性加载所有 JSON 文件到内存缓存（启动时调用）。"""
        for path in self._dir.glob("*.json"):
            name = path.stem
            try:
                with open(path, "r", encoding="utf-8") as f:
                    self._cache[name] = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._cache[name] = []

    async def flush_all(self) -> None:
        """强制刷新所有脏表到磁盘（关停时调用）。"""
        for name in list(self._dirty):
            await self._flush_one(name)

    async def flush(self, name: str) -> None:
        """刷新指定表到磁盘（关键业务节点调用）。"""
        if name in self._dirty:
            await self._flush_one(name)

    async def _flush_one(self, name: str) -> None:
        """将指定表通过线程池写回 JSON 文件，不阻塞事件循环。"""
        path = self._path(name)
        data = self._cache.get(name, [])
        await asyncio.to_thread(self._write_file, path, data)
        self._dirty.discard(name)

    @staticmethod
    def _write_file(path: Path, data: list[dict[str, Any]]) -> None:
        """同步写文件（在线程池中执行）。"""
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def _mark_dirty(self, name: str) -> None:
        """标记表为脏（需刷盘）。"""
        self._dirty.add(name)

    async def _ensure_loaded(self, name: str) -> None:
        """确保指定表已加载到缓存。"""
        if name not in self._cache:
            await self.load_all()

    # ── 公开 CRUD 操作 ──

    async def all(self, name: str) -> list[dict[str, Any]]:
        """查询表中全部记录。"""
        await self._ensure_loaded(name)
        return self._cache.get(name, [])

    async def get(self, name: str, id_: str) -> dict[str, Any] | None:
        """按 ID 查询单条记录。"""
        await self._ensure_loaded(name)
        for item in self._cache.get(name, []):
            if item.get("id") == id_:
                return item
        return None

    async def find(self, name: str, key: str, value: Any) -> list[dict[str, Any]]:
        """按指定字段值筛选记录列表。"""
        await self._ensure_loaded(name)
        return [item for item in self._cache.get(name, []) if item.get(key) == value]

    async def insert(self, name: str, item: dict[str, Any]) -> dict[str, Any]:
        """插入一条新记录（自动生成 ID 和时间戳）。"""
        await self._ensure_loaded(name)
        async with self._lock(name):
            if "id" not in item:
                item["id"] = self._gen_id(name)
            now = datetime.utcnow().isoformat()
            item.setdefault("created_at", now)
            item.setdefault("updated_at", now)
            self._cache.setdefault(name, []).append(item)
            self._mark_dirty(name)
        return item

    async def update(self, name: str, id_: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        """按 ID 更新一条记录的部分字段。"""
        await self._ensure_loaded(name)
        async with self._lock(name):
            updates["updated_at"] = datetime.utcnow().isoformat()
            for item in self._cache.get(name, []):
                if item.get("id") == id_:
                    item.update(updates)
                    self._mark_dirty(name)
                    return item
        return None

    async def delete(self, name: str, id_: str) -> bool:
        """按 ID 删除一条记录。"""
        await self._ensure_loaded(name)
        async with self._lock(name):
            data = self._cache.get(name, [])
            new_data = [item for item in data if item.get("id") != id_]
            if len(new_data) < len(data):
                self._cache[name] = new_data
                self._mark_dirty(name)
                return True
        return False

    async def count(self, name: str) -> int:
        """统计表中记录总数。"""
        items = await self.all(name)
        return len(items)

    def _gen_id(self, prefix: str) -> str:
        """生成唯一 ID：{prefix}-{8位大写随机hex}。"""
        short = uuid.uuid4().hex[:8].upper()
        return f"{prefix}-{short}"

    def gen_id(self, prefix: str) -> str:
        """公开的 ID 生成方法（供外部预生成 ID 使用）。"""
        return self._gen_id(prefix)

    # ── 种子数据 ──

    async def seed_if_empty(self, name: str, items: list[dict[str, Any]]) -> None:
        """仅在表为空时插入种子数据。"""
        async with self._lock(name):
            await self._ensure_loaded(name)
            if not self._cache.get(name, []):
                for item in items:
                    item.setdefault("id", self._gen_id(name))
                    item.setdefault("created_at", datetime.utcnow().isoformat())
                    item.setdefault("updated_at", datetime.utcnow().isoformat())
                self._cache[name] = items
                self._mark_dirty(name)


# 全局 AsyncMockDataStore 单例
store = AsyncMockDataStore()
