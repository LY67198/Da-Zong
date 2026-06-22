"""Mock JSON 数据持久化层 — MVP 阶段的线程安全 JSON 文件存储。

使用 JSON 文件模拟数据库表，每张"表"对应 mock/ 目录下 {name}.json 文件。
提供 CRUD 操作和种子数据初始化，所有写操作受 threading.Lock 保护。
"""

import json
import uuid
import threading
from pathlib import Path
from datetime import datetime
from typing import Any

from app.core.config import settings


class MockDataStore:
    """线程安全的 JSON 文件数据存储。

    MVP 阶段替代 PostgreSQL/MySQL，数据按表名分文件存储在 mock/ 目录下。
    每个表有独立的线程锁，保证并发写入安全。
    ID 格式: {表名前缀}-{8位随机hex}，如 contracts-A1B2C3D4。
    """

    # 类级别锁字典：每个表一个 Lock
    _locks: dict[str, threading.Lock] = {}

    def __init__(self) -> None:
        """初始化存储目录（不存在则创建）。"""
        self._dir: Path = settings.mock_dir
        self._dir.mkdir(parents=True, exist_ok=True)

    def _lock(self, name: str) -> threading.Lock:
        """获取指定表的线程锁（不存在则创建）。

        Args:
            name: 表名

        Returns:
            对应表的 threading.Lock 实例
        """
        if name not in self._locks:
            self._locks[name] = threading.Lock()
        return self._locks[name]

    def _path(self, name: str) -> Path:
        """获取指定表的 JSON 文件路径。

        Args:
            name: 表名

        Returns:
            Path 对象，如 mock/contracts.json
        """
        return self._dir / f"{name}.json"

    def _read(self, name: str) -> list[dict[str, Any]]:
        """读取指定表的全部数据。

        Args:
            name: 表名

        Returns:
            字典列表，文件不存在时返回空列表
        """
        path = self._path(name)
        if not path.exists():
            return []
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _write(self, name: str, data: list[dict[str, Any]]) -> None:
        """覆写指定表的全部数据到文件。

        Args:
            name: 表名
            data: 待写入的数据列表
        """
        path = self._path(name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    # ── 公开 CRUD 操作 ──

    def all(self, name: str) -> list[dict[str, Any]]:
        """查询表中全部记录。

        Args:
            name: 表名

        Returns:
            全部记录的字典列表
        """
        with self._lock(name):
            return self._read(name)

    def get(self, name: str, id_: str) -> dict[str, Any] | None:
        """按 ID 查询单条记录。

        Args:
            name: 表名
            id_: 记录 ID

        Returns:
            匹配的字典，未找到时返回 None
        """
        with self._lock(name):
            for item in self._read(name):
                if item.get("id") == id_:
                    return item
        return None

    def find(self, name: str, key: str, value: Any) -> list[dict[str, Any]]:
        """按指定字段值筛选记录列表。

        Args:
            name: 表名
            key: 字段名
            value: 字段值

        Returns:
            匹配的字典列表
        """
        with self._lock(name):
            return [item for item in self._read(name) if item.get(key) == value]

    def insert(self, name: str, item: dict[str, Any]) -> dict[str, Any]:
        """插入一条新记录。

        自动生成 ID（未提供时）和时间戳。

        Args:
            name: 表名
            item: 待插入的字典

        Returns:
            插入后的完整记录（含自动生成的 id、created_at、updated_at）
        """
        if "id" not in item:
            item["id"] = self._gen_id(name)
        now = datetime.utcnow().isoformat()
        item.setdefault("created_at", now)
        item.setdefault("updated_at", now)
        with self._lock(name):
            data = self._read(name)
            data.append(item)
            self._write(name, data)
        return item

    def update(self, name: str, id_: str, updates: dict[str, Any]) -> dict[str, Any] | None:
        """按 ID 更新一条记录的部分字段。

        自动更新 updated_at 时间戳。

        Args:
            name: 表名
            id_: 记录 ID
            updates: 待更新的字段字典

        Returns:
            更新后的完整记录，未找到时返回 None
        """
        updates["updated_at"] = datetime.utcnow().isoformat()
        with self._lock(name):
            data = self._read(name)
            for item in data:
                if item.get("id") == id_:
                    item.update(updates)
                    self._write(name, data)
                    return item
        return None

    def delete(self, name: str, id_: str) -> bool:
        """按 ID 删除一条记录。

        Args:
            name: 表名
            id_: 记录 ID

        Returns:
            是否成功删除
        """
        with self._lock(name):
            data = self._read(name)
            new_data = [item for item in data if item.get("id") != id_]
            if len(new_data) < len(data):
                self._write(name, new_data)
                return True
        return False

    def count(self, name: str) -> int:
        """统计表中记录总数。

        Args:
            name: 表名

        Returns:
            记录数量
        """
        return len(self.all(name))

    def _gen_id(self, prefix: str) -> str:
        """生成唯一 ID：{prefix}-{8位大写随机hex}。

        Args:
            prefix: 表名前缀，如 "contracts"

        Returns:
            生成的 ID，如 "contracts-A1B2C3D4"
        """
        short = uuid.uuid4().hex[:8].upper()
        return f"{prefix}-{short}"

    def gen_id(self, prefix: str) -> str:
        """公开的 ID 生成方法（供外部预生成 ID 使用）。

        Args:
            prefix: 表名前缀

        Returns:
            生成的唯一 ID
        """
        return self._gen_id(prefix)

    # ── 种子数据 ──

    def seed_if_empty(self, name: str, items: list[dict[str, Any]]) -> None:
        """仅在表为空时插入种子数据。

        自动补全每条记录的 id 和时间戳。

        Args:
            name: 表名
            items: 种子数据列表
        """
        with self._lock(name):
            if not self._read(name):
                for item in items:
                    item.setdefault("id", self._gen_id(name))
                    item.setdefault("created_at", datetime.utcnow().isoformat())
                    item.setdefault("updated_at", datetime.utcnow().isoformat())
                self._write(name, items)


# 全局 MockDataStore 单例 — 所有 service 层通过此实例操作数据
store = MockDataStore()
