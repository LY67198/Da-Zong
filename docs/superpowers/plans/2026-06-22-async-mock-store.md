# Async Mock Store 重写 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 MockDataStore 从同步 threading.Lock + 全量文件读写 重写为 AsyncMockDataStore（内存缓存 + asyncio.Lock + 后台异步刷盘），消除 230s 审查瓶颈。

**Architecture:** 数据主存从 JSON 文件迁移到内存 dict，所有写操作仅修改内存缓存并标记脏表，后台通过 `asyncio.to_thread` 异步刷盘。store 方法全部改为 `async def`，调用方统一加 `await`。

**Tech Stack:** Python 3.13, FastAPI, asyncio

**影响范围:** 8 个文件，70 处 store 调用点

---

### Task 1: Rewrite MockDataStore → AsyncMockDataStore

**Files:**
- Modify: `backend/app/mock/data.py`

- [ ] **Step 1: Replace data.py with async in-memory store**

Replace the entire file content:

```python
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
```

- [ ] **Step 2: Verify data.py has no syntax errors**

```bash
cd backend && python -c "from app.mock.data import store; print('OK')"
```

Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/app/mock/data.py
git commit -m "refactor: rewrite MockDataStore as AsyncMockDataStore with in-memory cache"
```

---

### Task 2: Update seed.py and main.py (entry points)

**Files:**
- Modify: `backend/app/mock/seed.py`
- Modify: `backend/app/main.py`

- [ ] **Step 1: Make seed function async**

Edit `backend/app/mock/seed.py` — add `await` to all `store.seed_if_empty()` calls and make function `async`:

```python
"""MVP 演示用种子数据填充模块。"""

from app.mock.data import store


async def seed_demo_data() -> None:
    """向空的 mock 表中插入演示数据（已有数据时跳过）。"""

    # ── 演示用户 ──
    await store.seed_if_empty("users", [
        {"id": "USER-001", "name": "李法务", "role": "legal"},
        {"id": "USER-002", "name": "张采购", "role": "procurement"},
        {"id": "USER-003", "name": "王财务", "role": "finance"},
        {"id": "USER-004", "name": "陈管理", "role": "admin"},
    ])

    # ── 示例合同（待解析状态） ──
    await store.seed_if_empty("contracts", [
        {
            "id": "CT-0001",
            "title": "山西焦煤集团煤炭采购合同",
            "commodity_type": "煤炭",
            "contract_type": "采购合同",
            "counterparty": "山西焦煤集团有限责任公司",
            "raw_text": None,
            "status": "待解析",
        },
    ])

    # ── 知识库文档（待索引状态） ──
    await store.seed_if_empty("knowledge_documents", [
        {
            "id": "KD-0001",
            "title": "大宗商品采购合同审查指引",
            "source_type": "企业合同知识库",
            "effective_date": "2025-01-01",
            "scope": "适用于煤炭、钢材、有色金属等大宗商品采购合同审查",
            "indexed": False,
            "chunk_count": 0,
        },
        {
            "id": "KD-0002",
            "title": "中华人民共和国民法典（合同编）相关条款",
            "source_type": "法规",
            "effective_date": "2021-01-01",
            "scope": "合同履行、违约责任、争议解决相关条款",
            "indexed": False,
            "chunk_count": 0,
        },
        {
            "id": "KD-0003",
            "title": "煤炭买卖合同纠纷典型案例汇编",
            "source_type": "行业案例",
            "effective_date": "2024-06-01",
            "scope": "煤炭行业合同纠纷常见风险点和判决要点",
            "indexed": False,
            "chunk_count": 0,
        },
    ])
```

- [ ] **Step 2: Update main.py lifespan to be async**

Edit `backend/app/main.py` — add `await` to `seed_demo_data()` and `store.load_all()` + `store.flush_all()` in lifespan:

```python
"""大宗商品交易合同风险审查系统 — FastAPI 应用入口。"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.contracts import router as contracts_router
from app.api.review import router as review_router
from app.api.knowledge import router as knowledge_router
from app.api.audit import router as audit_router
from app.api.report import router as report_router
from app.mock.seed import seed_demo_data
from app.mock.data import store
from app.rag.engine import rag_engine


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """应用生命周期管理：加载 mock 数据、初始化种子数据和 RAG 引擎。"""
    # startup: 加载所有 JSON 到内存 → 填充 demo 数据 → 初始化 RAG
    await store.load_all()
    await seed_demo_data()
    rag_engine.initialize()
    yield
    # shutdown: 刷盘所有脏表
    await store.flush_all()


app = FastAPI(
    title="大宗商品交易合同风险审查系统",
    version="0.1.0",
    description="MVP - contract parsing, clause splitting, risk review with SSE streaming",
    lifespan=lifespan,
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册各模块路由
app.include_router(contracts_router)
app.include_router(review_router)
app.include_router(knowledge_router)
app.include_router(audit_router)
app.include_router(report_router)


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """健康检查端点。"""
    return {"status": "ok", "version": "0.1.0"}
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/mock/seed.py backend/app/main.py
git commit -m "refactor: make seed and lifespan async, add store load/flush"
```

---

### Task 3: Update audit_service.py (2 call sites)

**Files:**
- Modify: `backend/app/services/audit_service.py`

- [ ] **Step 1: Make log_event and query async, add await to store calls**

In `log_event()` — change `store.insert(self.TABLE, log_entry)` to `await store.insert(self.TABLE, log_entry)` and make function `async`.

In `query_logs()` — change `store.all(self.TABLE)` to `await store.all(self.TABLE)` and make function `async`.

Read the file to see exact line numbers. Key changes:

```python
async def log_event(self, ...) -> None:
    ...
    await store.insert(self.TABLE, log_entry)

async def query_logs(self, ...) -> dict:
    ...
    all_logs = await store.all(self.TABLE)
    ...
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/services/audit_service.py
git commit -m "refactor: make audit_service methods async"
```

---

### Task 4: Update knowledge_service.py (6 call sites)

**Files:**
- Modify: `backend/app/services/knowledge_service.py`

- [ ] **Step 1: Add await to all store calls, make all functions async**

Six store calls that need `await`:
- `store.insert("knowledge_documents", ...)`
- `store.get("knowledge_documents", doc_id)` (2 calls)
- `store.all("knowledge_documents")`
- `store.update("knowledge_documents", doc_id, ...)` (2 calls)

Every function that contains a store call must become `async def`. This means:
- `create_knowledge_document()` → `async def`
- `get_knowledge_document()` → `async def`
- `list_knowledge_documents()` → `async def`
- `upload_knowledge_text()` → `async def`
- `index_knowledge_document()` → `async def`

Read the file and add `await` before each `store.xxx()` call, then change each function to `async def`.

- [ ] **Step 2: Commit**

```bash
git add backend/app/services/knowledge_service.py
git commit -m "refactor: make knowledge_service methods async"
```

---

### Task 5: Update contract_service.py (18 call sites)

**Files:**
- Modify: `backend/app/services/contract_service.py`

- [ ] **Step 1: Add await to all store calls, make all functions async**

18 store calls across these functions:
- `create_contract()` — `store.insert` + `store.get`
- `get_contract()` — `store.get`
- `delete_contract()` — `store.get`, `store.find` (×4), `store.delete` (×4), `store.delete`
- `list_contracts()` — `store.all`, `store.find` (×2)
- `set_contract_text()` — `store.update`
- `_set_contract_text()` — `store.update`
- `_split_clauses_impl()` — `store.find`, `store.delete` (×N), `store.insert` (×N), `store.update`
- `get_clauses()` — `store.find`
- `reclassify_clause()` — `store.update`

Read the file, add `await` before each `store.xxx()` call, change each function to `async def`.

- [ ] **Step 2: Commit**

```bash
git add backend/app/services/contract_service.py
git commit -m "refactor: make contract_service methods async"
```

---

### Task 6: Update review_service.py (25 call sites) + LLM optimizations

**Files:**
- Modify: `backend/app/services/review_service.py`

This is the most critical file. Changes fall into three categories:
1. Add `await` to 25 store calls
2. Make `init_chat_model` a module-level singleton
3. Add 30s timeout to LLM calls
4. Add `progress_update` SSE events

- [ ] **Step 1: Extract LLM model as module-level singleton**

At the top of the file, after imports, add:

```python
# 模块级 LLM 单例（避免每条条款重复创建）
_llm_model = None
_model_lock = asyncio.Lock()

async def _get_llm():
    """获取或初始化 DeepSeek Chat 模型实例（单例）。"""
    global _llm_model
    if _llm_model is None and settings.api_key and settings.base_url:
        async with _model_lock:
            if _llm_model is None:
                _llm_model = init_chat_model(
                    model=settings.model,
                    model_provider="openai",
                    api_key=settings.api_key,
                    base_url=settings.base_url,
                    temperature=0.1,
                )
    return _llm_model
```

- [ ] **Step 2: Update _llm_review to use singleton + timeout + async store**

Replace `_llm_review` function:

```python
async def _llm_review(clause_text: str, clause_type: str, evidence: list[dict]) -> list[dict]:
    """使用 DeepSeek Chat + RAG 证据进行条款风险审查（异步）。

    失败时逐级回退：超时 → 重试 → 回退到关键词规则。
    """
    evidence_text = "\n".join([
        f"[{e.get('source_type', '')}] {e.get('source_title', '')}: {e.get('chunk_text', '')}"
        for e in evidence
    ]) if evidence else "未检索到直接相关知识依据，请基于合同审查一般原则进行判断。"

    # 校验 API 配置
    llm = await _get_llm()
    if not llm:
        return _match_risks(clause_text, clause_type)

    chain = REVIEW_PROMPT | llm | StrOutputParser()

    async def _try_parse() -> dict | None:
        """尝试调用 LLM 并解析 JSON，30s 超时。"""
        try:
            raw = await asyncio.wait_for(chain.ainvoke({
                "clause_text": clause_text,
                "clause_type": clause_type,
                "evidence_text": evidence_text,
            }), timeout=30)
            raw = raw.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[-1].rsplit("\n```", 1)[0]
            result = json.loads(raw)

            risk_level = result.get("risk_level", "无明显风险")
            if risk_level not in ("高", "中", "低", "无明显风险"):
                risk_level = "无明显风险"

            return {
                "risk_level": risk_level,
                "risk_type": result.get("risk_type", ""),
                "issue_summary": result.get("issue_summary", ""),
                "suggestion": result.get("suggestion", ""),
                "suggested_text": result.get("suggested_text", ""),
            }
        except (asyncio.TimeoutError, Exception):
            return None

    # 第一次尝试
    result = await _try_parse()
    if result:
        return [result]

    # 重试一次
    result = await _try_parse()
    if result:
        return [result]

    # 兜底：回退到关键词规则
    return _match_risks(clause_text, clause_type)
```

- [ ] **Step 3: Make _check_role_permission async**

```python
async def _check_role_permission(reviewer_id: str, entity: dict, entity_type: str) -> None:
    ...
    user = await store.get("users", reviewer_id)
    ...
```

- [ ] **Step 4: Update all other functions to async + await store calls**

- `create_review_task()` → `async def`, await: `store.get`, `store.find`, `store.insert`, `store.update`
- `get_review_task()` → `async def`, await: `store.get`
- `get_review_results()` → `async def`, await: `store.find`
- `update_review_result()` → `async def`, await: `store.get`, `store.update`, call `await _check_role_permission()`
- `run_review_task()` → already `async`, await all store calls: `store.get`, `store.find`, `store.update` (×6), `store.insert` (×2)
- `_generate_checklists()` → `async def`, await: `store.find`, `store.delete`, `store.insert`
- `get_checklists()` → `async def`, await: `store.find`
- `update_checklist_item()` → `async def`, await: `store.get`, `store.update`, call `await _check_role_permission()`
- **Add cleanup of old review_results in create_review_task** — before inserting new task, delete old results and checklists for this contract
- **Add `progress_update` SSE event** in `run_review_task` after counter update
- **Add `await store.flush("review_results")` and `await store.flush("review_tasks")`** in `run_review_task` after persistence

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/review_service.py
git commit -m "refactor: make review_service async, add LLM singleton, timeout, and progress_update SSE"
```

---

### Task 7: Update report_service.py (18 call sites)

**Files:**
- Modify: `backend/app/services/report_service.py`

- [ ] **Step 1: Add await to all store calls, make all functions async**

Make all functions `async def` and add `await` to 18 store calls:
- `create_report_task()` — `store.insert`
- `get_report_task()` — `store.get`
- `get_contract_reports()` — `store.find`
- `get_all_reports()` — `store.all` (×2)
- `_generate_report()` — `store.get` (×2), `store.update` (×2), `store.find` (×4), `store.all`

Read the file for exact call sites, add `await` before each `store.xxx()`.

- [ ] **Step 2: Commit**

```bash
git add backend/app/services/report_service.py
git commit -m "refactor: make report_service methods async"
```

---

### Task 8: Update API routes

**Files:**
- Modify: `backend/app/api/report.py`
- Modify: `backend/app/api/review.py`
- Modify: `backend/app/api/contracts.py`
- Modify: `backend/app/api/audit.py`
- Modify: `backend/app/api/knowledge.py` (if any store calls)

- [ ] **Step 1: Update report.py**

`create_report` already uses `store.get` — add `await`. Ensure `async def`.

- [ ] **Step 2: Update review.py**

The `create_review_task` endpoint calls `review_service.create_review_task()` and `review_service.run_review_task()` — both now async. Add `await`.

The sync endpoints (`get_review_task`, `get_review_results`, `update_review_result`, `get_checklists`, `update_checklist_item`) that call service methods must become `async def` since the service methods are now async.

- [ ] **Step 3: Update contracts.py**

All endpoints calling `contract_service` methods must become `async def` and `await` the service calls.

- [ ] **Step 4: Update audit.py**

`get_audit_logs` calls `audit_service.query_logs()` which is now async. Make endpoint `async def` and add `await`.

- [ ] **Step 5: Update knowledge.py**

All endpoints calling `knowledge_service` methods must become `async def` and `await` the service calls.

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/report.py backend/app/api/review.py backend/app/api/contracts.py backend/app/api/audit.py backend/app/api/knowledge.py
git commit -m "refactor: make API endpoints async to await new async services"
```

---

### Task 9: Frontend progress refinement

**Files:**
- Modify: `frontend/src/stores/review.js`
- Modify: `frontend/src/utils/sse.js`

- [ ] **Step 1: Add progress_update handler in sse.js**

Add handler for the new `progress_update` SSE event type:

```js
// In subscribeToReviewEvents, after es.addEventListener('clause_completed', ...):
es.addEventListener('progress_update', (e) => {
  callbacks.onProgressUpdate?.(JSON.parse(e.data))
})
```

- [ ] **Step 2: Add onProgressUpdate callback in review.js store**

Add the callback in the `startReview` function, in the `subscribeToReviewEvents` call:

```js
onProgressUpdate(data) {
  // data = { completed, total, high, medium, low }
  progress.value = { completed: data.completed, total: data.total }
  statusMessage.value = `审查中 ${data.completed} / ${data.total} — ${data.high} 高风险, ${data.medium} 中风险`
},
```

And update the `onTaskStarted` handler to use the same granular format.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/stores/review.js frontend/src/utils/sse.js
git commit -m "feat: add progress_update SSE handler for real-time review progress"
```

---

### Task 10: Integration test — verify end-to-end

**Files:**
- Verify only, no new files

- [ ] **Step 1: Start backend and verify startup**

```bash
cd backend && timeout 8 bash -c 'uvicorn app.main:app --host 127.0.0.1 --port 8000 2>&1 | head -20' || true
```

Expected: no import errors, app starts successfully.

- [ ] **Step 2: Run a review and benchmark**

```bash
# Start backend in background
cd backend && uvicorn app.main:app --host 127.0.0.1 --port 8000 &
sleep 3

# Time a review
START=$(date +%s)
TASK_RESP=$(curl -s -X POST http://127.0.0.1:8000/api/contracts/contracts-4A0069D3/review-tasks)
TASK_ID=$(echo "$TASK_RESP" | python -c "import sys,json; print(json.load(sys.stdin)['id'])")
echo "Task: $TASK_ID"

while true; do
  STATUS=$(curl -s http://127.0.0.1:8000/api/review-tasks/$TASK_ID | python -c "import sys,json; d=json.load(sys.stdin); print(f'{d[\"status\"]} | {d[\"completed_clauses\"]}/{d[\"total_clauses\"]}')")
  echo "[$(date +%H:%M:%S)] $STATUS"
  if echo "$STATUS" | grep -qE "已完成|失败"; then break; fi
  sleep 2
done

END=$(date +%s)
echo "Total: $((END - START))s (was 230s before fix)"
```

The review should complete in **30-60 seconds** (vs. 230s before).

- [ ] **Step 3: Verify frontend builds**

```bash
cd frontend && npm run build
```

Expected: build succeeds with no errors.

---

## Self-Review Summary

**Spec coverage:**
- [x] MockDataStore → AsyncMockDataStore rewrite — Task 1
- [x] In-memory cache + async flush — Task 1
- [x] All callers updated (70 call sites) — Tasks 2-8
- [x] LLM model singleton — Task 6, Step 1
- [x] LLM 30s timeout — Task 6, Step 2
- [x] Frontend progress_update — Task 9
- [x] Old data cleanup in create_review_task — Task 6, Step 4

**Placeholder scan:** No TBD, TODO, or incomplete sections.

**Type consistency:** `AsyncMockDataStore` methods all return same types as old `MockDataStore`. All `async def` signatures consistent.
