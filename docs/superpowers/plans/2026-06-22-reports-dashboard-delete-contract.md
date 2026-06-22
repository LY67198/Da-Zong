# Reports Dashboard & Delete Contract Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the placeholder `/reports` page with a dashboard (stats + list) and add cascade-delete for contracts.

**Architecture:** New backend endpoint `GET /api/reports` aggregates all report tasks with contract titles; `DELETE /api/contracts/{id}` cascades through all mock JSON tables. Frontend `ReportsPage.vue` rewrites to dashboard layout; `ContractCard.vue` gains a hover-visible delete button with inline confirmation modal.

**Tech Stack:** Python 3.13 + FastAPI (backend), Vue 3 + Pinia + Tailwind (frontend)

---

### Task 1: Add `contract_deleted` audit event type

**Files:**
- Modify: `backend/app/schemas/audit.py:13-20`

- [ ] **Step 1: Add CONTRACT_DELETED to AuditEventType enum**

```python
class AuditEventType(str, Enum):
    """审计事件类型枚举。"""
    TASK_CREATED = "task_created"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    REVIEW_RESULT_UPDATED = "review_result_updated"
    CHECKLIST_UPDATED = "checklist_updated"
    REPORT_GENERATED = "report_generated"
    CONTRACT_DELETED = "contract_deleted"
```

- [ ] **Step 2: Verify the change**

Run: `cd backend && uv run python -c "from app.schemas.audit import AuditEventType; print(AuditEventType.CONTRACT_DELETED)"`
Expected: `AuditEventType.CONTRACT_DELETED`

- [ ] **Step 3: Commit**

```bash
git add backend/app/schemas/audit.py
git commit -m "feat: add contract_deleted audit event type"
```

---

### Task 2: Add `get_all_reports()` to ReportService

**Files:**
- Modify: `backend/app/services/report_service.py` — add method after `get_contract_reports()`

- [ ] **Step 1: Add `get_all_reports()` method**

In `ReportService` class, after `get_contract_reports()` (line 73), add:

```python
    def get_all_reports(
        self,
        limit: int = 20,
        offset: int = 0,
        status_filter: Optional[str] = None,
        contract_id_filter: Optional[str] = None,
    ) -> dict:
        """获取全局报告聚合数据，包含统计和列表。

        遍历所有合同和报告任务，返回统计摘要和报告列表。
        列表项补齐 contract_title 方便前端展示。

        Args:
            limit: 返回条数上限
            offset: 跳过条数
            status_filter: 按状态筛选（可选）
            contract_id_filter: 按合同 ID 筛选（可选）

        Returns:
            {"stats": {...}, "items": [...]}
        """
        all_tasks = store.all(self.TABLE)
        contracts = store.all("contracts")
        contract_map = {c["id"]: c for c in contracts}

        # 按合同筛选
        if contract_id_filter:
            all_tasks = [t for t in all_tasks if t.get("contract_id") == contract_id_filter]
        # 按状态筛选
        if status_filter:
            all_tasks = [t for t in all_tasks if t.get("status") == status_filter]

        # 统计
        completed = sum(1 for t in all_tasks if t.get("status") == "已完成")
        processing = sum(1 for t in all_tasks if t.get("status") == "处理中")
        failed = sum(1 for t in all_tasks if t.get("status") == "失败")

        stats = {
            "total": len(all_tasks),
            "completed": completed,
            "processing": processing,
            "failed": failed,
        }

        # 排序：最新在前
        all_tasks.sort(key=lambda t: t.get("created_at", ""), reverse=True)

        # 分页 + 补齐 contract_title
        items = []
        for t in all_tasks[offset:offset + limit]:
            c = contract_map.get(t.get("contract_id", ""), {})
            items.append({
                "id": t["id"],
                "contract_id": t.get("contract_id", ""),
                "contract_title": c.get("title", ""),
                "format": t.get("format", "md"),
                "status": t.get("status", ""),
                "generated_by": t.get("generated_by", ""),
                "created_at": t.get("created_at", ""),
                "updated_at": t.get("updated_at", ""),
            })

        return {"stats": stats, "items": items}
```

- [ ] **Step 2: Verify the method exists**

Run: `cd backend && uv run python -c "from app.services.report_service import report_service; print(hasattr(report_service, 'get_all_reports'))"`
Expected: `True`

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/report_service.py
git commit -m "feat: add get_all_reports() to ReportService"
```

---

### Task 3: Add `GET /api/reports` endpoint

**Files:**
- Modify: `backend/app/api/report.py` — add new route

- [ ] **Step 1: Add the list_all_reports endpoint**

At the bottom of `report.py`, before or after `get_contract_reports()`, add:

```python
@router.get("/api/reports")
def list_all_reports(
    limit: int = 20,
    offset: int = 0,
    status: Optional[str] = None,
    contract_id: Optional[str] = None,
):
    """获取全局报告聚合数据（报告仪表盘）。

    可选查询参数：
    - limit/offset: 分页
    - status: 按状态筛选（已完成/处理中/失败）
    - contract_id: 按合同 ID 筛选

    Returns:
        {"stats": {...}, "items": [...]}
    """
    return report_service.get_all_reports(
        limit=limit,
        offset=offset,
        status_filter=status,
        contract_id_filter=contract_id,
    )
```

Also add `Optional` import at top of file if not already present:

```python
from typing import Optional
```

Check top of file — it already has this import at line 9.

- [ ] **Step 2: Verify endpoint is registered**

Run: `cd backend && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 &` (start in background), then:

```bash
sleep 2 && curl -s http://127.0.0.1:8000/api/reports | python -m json.tool
```

Expected: `{"stats": {"total": ..., ...}, "items": [...]}`

Kill uvicorn after test: `kill %1`

- [ ] **Step 3: Commit**

```bash
git add backend/app/api/report.py
git commit -m "feat: add GET /api/reports aggregation endpoint"
```

---

### Task 4: Add `delete_contract()` to ContractService

**Files:**
- Modify: `backend/app/services/contract_service.py` — add function

- [ ] **Step 1: Add cascade delete function**

After `get_contract()` (around line 50), add:

```python
def delete_contract(contract_id: str) -> bool:
    """级联删除合同及其所有关联数据。

    删除范围：
    - 合同本身 (contracts)
    - 条款 (clauses)
    - 审查任务 (review_tasks)
    - 审查结果 (review_results)
    - 清单 (checklists)
    - 报告任务 (report_tasks)
    - 报告文件 (reports/ 目录)
    - 审计日志 (audit_logs) — 保留不删

    Args:
        contract_id: 合同唯一标识

    Returns:
        是否成功删除
    """
    contract = store.get("contracts", contract_id)
    if not contract:
        return False

    # 级联删除各表的关联记录
    for table in ["clauses", "review_tasks", "review_results", "checklists", "report_tasks"]:
        related = store.find(table, "contract_id", contract_id)
        for item in related:
            store.delete(table, item["id"])

    # 删除对应的报告文件
    report_tasks = store.find("report_tasks", "contract_id", contract_id)
    from pathlib import Path
    reports_dir = Path(__file__).parent.parent.parent / "reports"
    for rt in report_tasks:
        fp = rt.get("file_path")
        if fp:
            fpath = Path(fp)
            if fpath.exists():
                fpath.unlink(missing_ok=True)

    # 删除合同本身
    return store.delete("contracts", contract_id)
```

The `Path` import is already available at module level in `report_service.py` but not in `contract_service.py`. Add `from pathlib import Path` at the top — actually check: it's not imported in contract_service.py. We need to add it. Add at top around line 7-8:

```python
from pathlib import Path
```

(Actually, `pathlib` isn't currently imported in contract_service.py. We can use it inline as done above with `from pathlib import Path` inside the function body — or add it to top-level imports. Better to add it at the top for cleanliness. Since `datetime` is already imported at line 7, add `from pathlib import Path` after line 7.)

Wait, re-reading the existing code — there's no pathlib import. Let me keep it simple and just use os.path and os.unlink instead, or add the import at the top. I'll add it at the top level since the existing pattern uses top-level imports.

- [ ] **Step 2: Verify deletion**

Run: `cd backend && uv run python -c "
from app.mock.data import store
from app.services.contract_service import delete_contract
# Test with a non-existent contract
assert delete_contract('NOT-EXISTS') == False
print('Non-existent contract correctly returns False')
"`

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/contract_service.py
git commit -m "feat: add cascade delete_contract() to contract service"
```

---

### Task 5: Add `DELETE /api/contracts/{id}` endpoint

**Files:**
- Modify: `backend/app/api/contracts.py` — add route

- [ ] **Step 1: Add DELETE endpoint with audit logging**

At the bottom of `contracts.py`, add:

```python
@router.delete("/{contract_id}")
def delete_contract(contract_id: str) -> dict:
    """级联删除合同及其所有关联数据。

    审计日志保留不删，并记录 contract_deleted 事件。

    Args:
        contract_id: 合同唯一标识
    """
    from app.services.audit_service import audit_service
    from app.schemas.audit import AuditEventType

    contract = contract_service.get_contract(contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="合同不存在")

    success = contract_service.delete_contract(contract_id)
    if not success:
        raise HTTPException(status_code=500, detail="删除失败")

    # 审计埋点
    audit_service.log_event(
        event_type=AuditEventType.CONTRACT_DELETED,
        entity_type="contract",
        entity_id=contract_id,
        actor_id="system",
        contract_id=contract_id,
    )

    return {"deleted": True, "contract_id": contract_id}
```

- [ ] **Step 2: Test the endpoint**

Start backend: `cd backend && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 &`

```bash
sleep 2
# Test 404
curl -s -X DELETE http://127.0.0.1:8000/api/contracts/NOT-EXISTS
# Expected: {"detail":"合同不存在"}

# Test successful delete (use an actual contract ID from mock data)
curl -s -X DELETE http://127.0.0.1:8000/api/contracts/CT-0002
# Expected: {"deleted":true,"contract_id":"CT-0002"}
```

Kill uvicorn after: `kill %1`

> Note: This deletes a mock contract. Running `seed_demo_data` on next restart will restore it.

- [ ] **Step 3: Commit**

```bash
git add backend/app/api/contracts.py
git commit -m "feat: add DELETE /api/contracts/{id} endpoint"
```

---

### Task 6: Add frontend API helpers (`getAllReports`, `deleteContract`)

**Files:**
- Modify: `frontend/src/utils/api.js`

- [ ] **Step 1: Add getAllReports and deleteContract to api object**

In `api.js`, add within the `api` object:

Under `// ── 报告 ──` section, add after line 54 (`getContractReports`):

```js
  getAllReports: (params = {}) => {
    const qs = new URLSearchParams(params).toString()
    return request(`/reports${qs ? `?${qs}` : ''}`)
  },
```

Under (or near) `// ── 合同 ──` section, add after line 21 (`uploadContractFile`):

```js
  deleteContract: (id) => request(`/contracts/${id}`, { method: 'DELETE' }),
```

- [ ] **Step 2: Verify the file parses correctly**

Run: `cd frontend && node -e "const { api } = require('./src/utils/api.js')"` — this won't work with ESM. Instead:

Run: `cd frontend && npx vite build --emptyOutDir 2>&1 | tail -5`
Expected: no build errors

- [ ] **Step 3: Commit**

```bash
git add frontend/src/utils/api.js
git commit -m "feat: add getAllReports and deleteContract API helpers"
```

---

### Task 7: Add `fetchAllReports` to Reports Store

**Files:**
- Modify: `frontend/src/stores/reports.js`

- [ ] **Step 1: Add fetchAllReports action**

After `downloadUrl` (line 23), add:

```js
  async function fetchAllReports(params = {}) {
    loading.value = true
    try { list.value = await api.getAllReports(params) }
    finally { loading.value = false }
  }
```

The `list` ref will now hold `{ stats: {...}, items: [...] }` when called via `fetchAllReports`, and `[...]` when called via `fetchContractReports`. Add a separate ref for dashboard data to keep them clean:

Actually, re-reading the store, it uses `list` for both contract-specific reports and (now) all reports. Better to add a dedicated `dashboard` ref:

```js
  const dashboard = ref({ stats: { total: 0, completed: 0, processing: 0, failed: 0 }, items: [] })

  async function fetchAllReports(params = {}) {
    loading.value = true
    try { dashboard.value = await api.getAllReports(params) }
    finally { loading.value = false }
  }
```

Update the return statement to include `dashboard`:

```js
  return { list, dashboard, loading, fetchContractReports, createReport, checkStatus, downloadUrl, fetchAllReports }
```

- [ ] **Step 2: Verify build**

Run: `cd frontend && npx vite build --emptyOutDir 2>&1 | tail -5`
Expected: no build errors

- [ ] **Step 3: Commit**

```bash
git add frontend/src/stores/reports.js
git commit -m "feat: add fetchAllReports to reports store with dashboard ref"
```

---

### Task 8: Add `deleteContract` to Contracts Store

**Files:**
- Modify: `frontend/src/stores/contracts.js`

- [ ] **Step 1: Add deleteContract action**

After `uploadFile` (line 49), add:

```js
  async function deleteContract(id) {
    await api.deleteContract(id)
    list.value = list.value.filter(c => c.id !== id)
  }
```

Update the return statement to include `deleteContract`:

```js
  return { list, current, clauses, loading, error, fetchList, fetchOne, create, setText, uploadFile, fetchClauses, deleteContract }
```

- [ ] **Step 2: Verify build**

Run: `cd frontend && npx vite build --emptyOutDir 2>&1 | tail -5`
Expected: no build errors

- [ ] **Step 3: Commit**

```bash
git add frontend/src/stores/contracts.js
git commit -m "feat: add deleteContract to contracts store"
```

---

### Task 9: Rewrite ReportsPage.vue as Dashboard

**Files:**
- Modify: `frontend/src/views/ReportsPage.vue` — full rewrite

- [ ] **Step 1: Replace entire file content**

```vue
<template>
  <div>
    <h2 class="text-[24px] font-semibold text-text-primary mb-6">报告中心</h2>

    <!-- 加载中 -->
    <div v-if="store.loading" class="grid grid-cols-4 gap-4 mb-6">
      <SkeletonCard v-for="n in 4" :key="n" />
    </div>

    <!-- 统计卡片 -->
    <div v-else class="grid grid-cols-4 gap-4 mb-6">
      <div class="glass-panel p-4 text-center">
        <div class="text-[28px] font-bold text-text-primary">{{ store.dashboard.stats.total }}</div>
        <div class="text-[12px] text-text-placeholder">总报告</div>
      </div>
      <div class="glass-panel p-4 text-center" style="background:#e8f5e9;">
        <div class="text-[28px] font-bold" style="color:#2e7d32;">{{ store.dashboard.stats.completed }}</div>
        <div class="text-[12px]" style="color:#666;">已完成</div>
      </div>
      <div class="glass-panel p-4 text-center" style="background:#fff3e0;">
        <div class="text-[28px] font-bold" style="color:#ef6c00;">{{ store.dashboard.stats.processing }}</div>
        <div class="text-[12px]" style="color:#666;">处理中</div>
      </div>
      <div class="glass-panel p-4 text-center" style="background:#ffebee;">
        <div class="text-[28px] font-bold" style="color:#c62828;">{{ store.dashboard.stats.failed }}</div>
        <div class="text-[12px]" style="color:#666;">失败</div>
      </div>
    </div>

    <!-- 筛选栏 -->
    <div class="flex items-center gap-3 mb-4">
      <select
        v-model="statusFilter"
        @change="fetchData"
        class="text-[13px] px-3 py-2 rounded-input border border-black/10 bg-white text-text-primary"
      >
        <option value="">全部状态</option>
        <option value="已完成">已完成</option>
        <option value="处理中">处理中</option>
        <option value="失败">失败</option>
      </select>
      <select
        v-model="contractFilter"
        @change="fetchData"
        class="text-[13px] px-3 py-2 rounded-input border border-black/10 bg-white text-text-primary"
      >
        <option value="">全部合同</option>
        <option v-for="c in contracts" :key="c.id" :value="c.id">{{ c.id }} {{ c.title }}</option>
      </select>
    </div>

    <!-- 空态 -->
    <EmptyState v-if="store.dashboard.items.length === 0 && !store.loading" title="暂无报告" description="合同详情页中生成的报告将在此汇总展示" />

    <!-- 报告列表 -->
    <div v-else class="glass-panel overflow-hidden">
      <div class="grid grid-cols-[1fr_2fr_80px_80px_120px_80px] gap-3 px-5 py-3 bg-black/2 text-[12px] text-text-placeholder font-medium border-b border-black/5">
        <span>报告 ID</span>
        <span>合同</span>
        <span>格式</span>
        <span>状态</span>
        <span>时间</span>
        <span>操作</span>
      </div>
      <div
        v-for="r in store.dashboard.items"
        :key="r.id"
        class="grid grid-cols-[1fr_2fr_80px_80px_120px_80px] gap-3 px-5 py-3.5 border-b border-black/5 last:border-b-0 text-[13px] items-center"
      >
        <span class="font-mono text-[12px] text-text-secondary">{{ r.id }}</span>
        <router-link :to="`/contracts/${r.contract_id}`" class="text-accent-link hover:underline truncate">
          {{ r.contract_title }}
        </router-link>
        <span>
          <span :class="r.format === 'md' ? 'bg-accent/10 text-accent' : 'bg-risk-medium/10 text-risk-medium'" class="text-[11px] px-2 py-0.5 rounded-full font-medium">
            {{ r.format === 'md' ? 'MD' : 'DOCX' }}
          </span>
        </span>
        <span :class="statusClass(r.status)" class="text-[12px]">{{ r.status }}</span>
        <span class="text-[12px] text-text-placeholder">{{ formatDate(r.created_at) }}</span>
        <span>
          <a
            v-if="r.status === '已完成'"
            :href="store.downloadUrl(r.id)"
            class="text-[12px] text-accent-link hover:underline"
          >
            下载
          </a>
          <span v-else class="text-[12px] text-text-placeholder">—</span>
        </span>
      </div>
    </div>

    <Toast :message="toastMsg" :type="toastType" :show="toastShow" @close="toastShow = false" />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useReportsStore } from '../stores/reports'
import { useContractsStore } from '../stores/contracts'
import SkeletonCard from '../components/SkeletonCard.vue'
import EmptyState from '../components/EmptyState.vue'
import Toast from '../components/Toast.vue'

const store = useReportsStore()
const contractsStore = useContractsStore()
const statusFilter = ref('')
const contractFilter = ref('')
const contracts = ref([])

const toastMsg = ref('')
const toastType = ref('info')
const toastShow = ref(false)

function statusClass(status) {
  if (status === '已完成') return 'text-risk-low'
  if (status === '处理中') return 'text-risk-medium'
  if (status === '失败') return 'text-risk-high'
  return 'text-text-placeholder'
}

function formatDate(s) {
  if (!s) return ''
  return new Date(s).toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

async function fetchData() {
  const params = {}
  if (statusFilter.value) params.status = statusFilter.value
  if (contractFilter.value) params.contract_id = contractFilter.value
  await store.fetchAllReports(params)
}

onMounted(async () => {
  await contractsStore.fetchList()
  contracts.value = contractsStore.list
  await fetchData()
})
</script>
```

- [ ] **Step 2: Verify build**

Run: `cd frontend && npx vite build --emptyOutDir 2>&1 | tail -5`
Expected: no build errors

- [ ] **Step 3: Commit**

```bash
git add frontend/src/views/ReportsPage.vue
git commit -m "feat: rewrite ReportsPage as dashboard with stats and list"
```

---

### Task 10: Add delete button + confirmation modal to ContractCard

**Files:**
- Modify: `frontend/src/components/ContractCard.vue`

- [ ] **Step 1: Full replacement of ContractCard.vue**

```vue
<template>
  <div class="glass-panel p-6 block relative group">
    <router-link :to="`/contracts/${contract.id}`" class="block hover:shadow-[0_2px_8px_rgba(0,0,0,0.06)] transition-shadow -m-6 mb-0">
      <div class="flex items-start justify-between mb-3 px-6 pt-6">
        <h3 class="text-[16px] font-semibold text-text-primary group-hover:text-accent-link transition-colors leading-snug line-clamp-2">
          {{ contract.title }}
        </h3>
        <span :class="statusClass" class="shrink-0 ml-2 text-[12px] px-2.5 py-1 rounded-full font-medium">
          {{ contract.status }}
        </span>
      </div>
      <div class="flex items-center gap-2 mb-4 px-6">
        <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ contract.commodity_type }}</span>
        <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ contract.contract_type }}</span>
      </div>
      <div class="flex items-center justify-between px-6 pb-6">
        <div class="flex items-center gap-3">
          <span v-if="contract.risk_count > 0" class="flex items-center gap-1.5 text-[13px]">
            <span class="w-2 h-2 rounded-full bg-risk-high" />
            <span class="text-text-secondary font-mono">{{ contract.risk_count }} 个风险</span>
          </span>
          <span v-else class="text-[13px] text-text-placeholder">暂无风险</span>
        </div>
        <span class="text-[13px] text-text-placeholder">{{ formatDate(contract.created_at) }}</span>
      </div>
    </router-link>

    <!-- 删除按钮 — hover 时显示 -->
    <button
      @click.prevent="showConfirm = true"
      class="absolute top-2 right-2 w-7 h-7 rounded-btn text-text-placeholder hover:text-risk-high hover:bg-risk-high/10 transition-all opacity-0 group-hover:opacity-100 flex items-center justify-center"
      title="删除合同"
    >
      <PhX :size="14" />
    </button>

    <!-- 确认弹窗 -->
    <Teleport to="body">
      <div
        v-if="showConfirm"
        class="fixed inset-0 z-50 flex items-center justify-center bg-black/30"
        @click.self="showConfirm = false"
      >
        <div class="bg-white rounded-xl shadow-[0_4px_24px_rgba(0,0,0,0.15)] p-6 w-[380px] max-w-[90vw]">
          <h3 class="text-[16px] font-semibold text-text-primary mb-2">确认删除</h3>
          <p class="text-[13px] text-text-secondary mb-2">
            确定要删除合同 <strong>{{ contract.title }}</strong> 吗？
          </p>
          <div class="text-[12px] text-risk-high p-3 rounded-lg mb-5" style="background:#ffebee;">
            此操作不可撤销。该合同的所有条款、审查结果、清单和报告将被一并删除。（审计日志保留）
          </div>
          <div class="flex gap-2 justify-end">
            <button
              @click="showConfirm = false"
              class="px-4 py-2 text-[13px] border border-black/10 rounded-btn bg-white hover:bg-black/5 transition-colors"
            >
              取消
            </button>
            <button
              @click="handleDelete"
              :disabled="deleting"
              class="px-4 py-2 text-[13px] rounded-btn text-white transition-colors disabled:opacity-50"
              style="background:#c62828;"
            >
              {{ deleting ? '删除中...' : '确认删除' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useContractsStore } from '../stores/contracts'
import { PhX } from '@phosphor-icons/vue'

const props = defineProps({ contract: Object })
const emit = defineEmits(['deleted'])
const contractsStore = useContractsStore()
const showConfirm = ref(false)
const deleting = ref(false)

const statusClass = computed(() => {
  const m = {
    '待解析': 'bg-black/4 text-text-secondary',
    '已解析': 'bg-accent/10 text-accent',
    '审查中': 'bg-risk-medium/10 text-risk-medium',
    '审查完成': 'bg-risk-low/10 text-risk-low',
    '复核完成': 'bg-risk-low/10 text-risk-low',
  }
  return m[props.contract.status] || 'bg-black/4 text-text-secondary'
})

function formatDate(s) {
  if (!s) return ''
  return new Date(s).toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })
}

async function handleDelete() {
  deleting.value = true
  try {
    await contractsStore.deleteContract(props.contract.id)
    showConfirm.value = false
  } catch (e) {
    showConfirm.value = false
  } finally {
    deleting.value = false
  }
}
</script>
```

Note: The card content is now wrapped in a `<div>` with `<router-link>` nested inside, while the delete button lives outside the link. This keeps the card clickable while the x button has its own click handler with `@click.prevent`.

- [ ] **Step 2: Verify build**

Run: `cd frontend && npx vite build --emptyOutDir 2>&1 | tail -10`
Expected: no build errors

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/ContractCard.vue
git commit -m "feat: add delete button and confirmation modal to ContractCard"
```

---

### Task 11: End-to-end verification

- [ ] **Step 1: Start backend and run quick API tests**

```bash
cd backend && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 &
sleep 2
echo "--- GET /api/reports ---"
curl -s http://127.0.0.1:8000/api/reports | python -m json.tool
echo "--- DELETE /api/contracts/CT-0002 ---"
curl -s -X DELETE http://127.0.0.1:8000/api/contracts/CT-0002
echo "--- Verify CT-0002 is gone ---"
curl -s http://127.0.0.1:8000/api/contracts/CT-0002
```

Expected:
- GET /api/reports: stats + items array
- DELETE: `{"deleted":true,"contract_id":"CT-0002"}`
- GET CT-0002: `{"detail":"合同不存在"}`

- [ ] **Step 2: Build frontend**

```bash
cd frontend && npx vite build --emptyOutDir 2>&1 | tail -5
```

Expected: no errors

- [ ] **Step 3: Commit final verification results**

```bash
git add -A
git commit -m "chore: end-to-end verification of reports dashboard and delete contract"
```

---

### Summary of commits

| # | Commit message |
|---|---|
| 1 | `feat: add contract_deleted audit event type` |
| 2 | `feat: add get_all_reports() to ReportService` |
| 3 | `feat: add GET /api/reports aggregation endpoint` |
| 4 | `feat: add cascade delete_contract() to contract service` |
| 5 | `feat: add DELETE /api/contracts/{id} endpoint` |
| 6 | `feat: add getAllReports and deleteContract API helpers` |
| 7 | `feat: add fetchAllReports to reports store with dashboard ref` |
| 8 | `feat: add deleteContract to contracts store` |
| 9 | `feat: rewrite ReportsPage as dashboard with stats and list` |
| 10 | `feat: add delete button and confirmation modal to ContractCard` |
| 11 | `chore: end-to-end verification` |
