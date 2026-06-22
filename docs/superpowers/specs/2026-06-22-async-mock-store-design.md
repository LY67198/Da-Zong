# Async Mock Store — 内存主存 + 异步后台刷盘

## 背景

合约审查（41 条条款）耗时 230 秒，进度不可见。诊断定位到 `MockDataStore`（`app/mock/data.py`）的同步 JSON 文件 I/O 是核心瓶颈。

## 问题诊断

现有 `MockDataStore` 三个致命缺陷：

1. **`threading.Lock` 阻塞事件循环** — async 协程在持有线程锁进行文件 I/O 时，整个事件循环被阻塞，其他协程全部挂起
2. **每次写操作 = 全量读 + 全量写** — `insert()` → `json.load(f)` → `data.append(item)` → `json.dump(data, f)`，O(n) 且 n 持续增长
3. **旧数据永不清理** — 同合同重审 3 次，`review_results.json` 堆积 3× 结果，文件越来越大、读写越来越慢

## 新架构

```
┌──────────────────────────────────────┐
│         AsyncMockDataStore            │
│                                      │
│  _cache: {                           │
│    "contracts": [{...}, {...}],      │  ← 全量在内存
│    "clauses": [{...}, ...],          │
│    ...                               │
│  }                                   │
│  _locks: { table → asyncio.Lock }    │  ← 每表独立锁
│  _dirty: set()                       │  ← 脏表标记
│                                      │
│  startup:  load_all()  一次性加载     │
│  read:     return _cache[name]       │  ← O(1)，无锁
│  write:    update _cache → mark dirty│  ← O(1)，纯内存
│  flush:    to_thread(write)          │  ← 后台异步，不阻塞
│  shutdown: flush_all()               │
└──────────────────────────────────────┘
```

### 关键设计决策

| 维度 | 旧 | 新 |
|---|---|---|
| 数据主存 | JSON 文件 | 内存 dict |
| 锁类型 | `threading.Lock` | `asyncio.Lock` |
| 读操作 | 每次 `open()` + `json.load()` | 直接返回 `_cache[name]` |
| 写操作 | 读全量 → 改一条 → 写全量 | 改内存 → `_dirty.add(table)` |
| I/O 策略 | 同步阻塞 | `asyncio.to_thread()` 扔进线程池 |
| 启动 | 按需懒加载 | `startup` 一次性全量加载 |
| 刷盘 | 每次写立即刷 | 后台定时 + 脏表阈值 |

### 写策略：Write-Back 缓存

- **立即生效**：对缓存的操作立即可见，`get()` / `find()` 能看到最新写入
- **延迟刷盘**：后台任务每 5 秒检查 `_dirty`，将脏表通过 `asyncio.to_thread()` 写回 JSON
- **强制刷盘**：提供 `flush()` 方法，关键路径（审查完成、报告生成）显式调用
- **关停保证**：FastAPI shutdown 事件中 `flush_all()`，确保不丢数据

### Start/Stop 生命周期

```python
# main.py startup
async def on_startup():
    await store.load_all()

# main.py shutdown
async def on_shutdown():
    await store.flush_all()
```

### API 签名变更

所有 store 方法从 `def` → `async def`，返回值不变：

```python
# 旧
def get(self, name: str, id_: str) -> dict | None: ...
def find(self, name: str, key: str, value: Any) -> list[dict]: ...
def insert(self, name: str, item: dict) -> dict: ...
def update(self, name: str, id_: str, updates: dict) -> dict | None: ...
def delete(self, name: str, id_: str) -> bool: ...
def all(self, name: str) -> list[dict]: ...
def count(self, name: str) -> int: ...
def seed_if_empty(self, name: str, items: list[dict]) -> None: ...

# 新
async def get(self, name: str, id_: str) -> dict | None: ...
async def find(self, name: str, key: str, value: Any) -> list[dict]: ...
async def insert(self, name: str, item: dict) -> dict: ...
async def update(self, name: str, id_: str, updates: dict) -> dict | None: ...
async def delete(self, name: str, id_: str) -> bool: ...
async def all(self, name: str) -> list[dict]: ...
async def count(self, name: str) -> int: ...
async def seed_if_empty(self, name: str, items: list[dict]) -> None: ...

# 新增
async def load_all(self) -> None: ...    # 一次性加载所有 JSON 到内存
async def flush_all(self) -> None: ...   # 强制刷新所有脏表
async def flush(self, name: str) -> None: ...  # 刷新单表
```

### 旧数据清理

- `create_review_task()` 中增加一步：创建新任务前，删除该合同的所有旧 `review_results` 和 `checklists`
- 防止数据文件和内存缓存无限增长

### 影响范围

约 10 个文件，约 60 处调用需要加 `await`：

```
app/mock/data.py                    — 改实现
app/mock/seed.py                    — 5 处 await
app/main.py                         — startup/shutdown 改 async
app/api/contracts.py                — 3 处
app/api/review.py                   — 2 处
app/api/report.py                   — 4 处
app/api/audit.py                    — 1 处
app/services/contract_service.py    — 15+ 处
app/services/review_service.py      — 15+ 处
app/services/knowledge_service.py   — 8 处
app/services/report_service.py      — 6 处
app/services/audit_service.py       — 3 处
```

所有调用 `store.xxx()` 的函数必须改为 `async def`。FastAPI 原生支持 `async def` 路由，无需额外适配。

### LLM Model 单例化（附带优化）

`review_service.py` 中 `init_chat_model()` 提取为模块级单例：

```python
# 新：模块级变量，只创建一次
_llm_model = None

def _get_llm():
    global _llm_model
    if _llm_model is None and settings.api_key and settings.base_url:
        _llm_model = init_chat_model(
            model=settings.model,
            model_provider="openai",
            api_key=settings.api_key,
            base_url=settings.base_url,
            temperature=0.1,
        )
    return _llm_model
```

### LLM 调用加超时（附带优化）

`_llm_review()` 中 `chain.ainvoke()` 加 30s 超时，超时自动回退到关键词规则：

```python
try:
    raw = await asyncio.wait_for(chain.ainvoke({...}), timeout=30)
except asyncio.TimeoutError:
    return _match_risks(clause_text, clause_type)
```

### 前端进度细化（附带优化）

`run_review_task()` 中增加 SSE 事件类型 `progress_update`，每完成一条推送实时进度：

```python
await sse_manager.publish(task_id, "progress_update", {
    "completed": counts["completed"],
    "total": len(clauses),
    "high": counts["high"],
    "medium": counts["medium"],
    "low": counts["low"],
})
```

前端 `stores/review.js` 注册 `progress_update` 回调，驱动 `ReviewProgressBar` 实时更新。

## 预期效果

| 指标 | 修复前 | 修复后 |
|---|---|---|
| 41 条审查耗时 | 230s | 预计 30~40s |
| 进度可见性 | 只有开始/结束 | 每条条款完成都推送 |
| 文件 I/O 阻塞 | 每次写阻塞 ~100ms | 0（全部异步） |
| 存储层锁类型 | threading.Lock | asyncio.Lock |
| 重审数据堆积 | 无限累积 | 自动清理 |

## 风险

- **进程崩溃可能丢数据**：write-back 缓存最多丢 5 秒内的脏数据。缓解——审查完成/报告生成等关键路径显式调用 `flush()`。
- **JSON 文件不再实时同步**：调试时直接读 JSON 可能看到旧数据。缓解——`flush()` 调用时机覆盖所有业务关键节点。
