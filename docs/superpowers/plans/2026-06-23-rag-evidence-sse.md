# RAG 证据 SSE 实时展示 — 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 RAG 检索证据通过 SSE `clause_completed` 事件实时推送，前端逐条展示证据来源。

**Architecture:** 后端在 `clause_completed` SSE 事件中补齐 `compliance_basis` 字段（数据已存在于内存，零额外计算）；前端 store 从 SSE 数据读取证据而非写死空数组；ClausePanel 列表项加证据数量徽标，ReviewDetailPanel 已有展示无需改动。

**Tech Stack:** Python/FastAPI (后端), Vue3/Pinia (前端)

---

### Task 1: 后端 — `clause_completed` SSE 事件加 `compliance_basis`

**Files:**
- Modify: `backend/app/services/review_service.py:742-751`

- [ ] **Step 1: 在 `clause_completed` 事件负载中新增 `compliance_basis` 字段**

将 line 742-751 的 SSE publish 调用改为：

```python
                # 通知前端：当前条款审查完成
                await sse_manager.publish(task_id, "clause_completed", {
                    "clause_id": clause["id"],
                    "clause_no": clause["clause_no"],
                    "review_result_id": result["id"],
                    "risk_level": primary["risk_level"],
                    "risk_type": primary["risk_type"],
                    "issue_summary": primary["issue_summary"],
                    "suggestion": primary["suggestion"],
                    "suggested_text": primary["suggested_text"],
                    "compliance_basis": [e.model_dump(mode="json") for e in evidence],
                })
```

`evidence` 变量已在 line 696 通过 `_build_evidence(rag_results)` 生成，无需额外计算。

- [ ] **Step 2: 验证后端语法正确**

```bash
cd backend && python -c "import ast; ast.parse(open('app/services/review_service.py').read()); print('Syntax OK')"
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/review_service.py
git commit -m "feat: add compliance_basis to clause_completed SSE event"
```

---

### Task 2: 前端 Store — 从 SSE 接收证据数据

**Files:**
- Modify: `frontend/src/stores/review.js:35-46`

- [ ] **Step 1: 在 `onClauseCompleted` 中从 SSE 数据读取 `compliance_basis`**

将 line 43 的 `compliance_basis: [],` 改为：

```js
      onClauseCompleted(data) {
        // data = { clause_id, clause_no, review_result_id, risk_level, risk_type, issue_summary, suggestion, compliance_basis }
        statusMessage.value = `已完成 ${progress.value.completed} / ${progress.value.total} 条款`
        results.value.push({
          id: data.review_result_id,
          clause_id: data.clause_id,
          risk_level: data.risk_level,
          risk_type: data.risk_type,
          issue_summary: data.issue_summary,
          suggestion: data.suggestion,
          suggested_text: data.suggested_text || '',
          compliance_basis: data.compliance_basis || [],
          need_human_review: data.risk_level === '高' || data.risk_level === '中',
          human_status: null,
        })
      },
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/stores/review.js
git commit -m "feat: accept compliance_basis from SSE clause_completed event"
```

---

### Task 3: 前端组件 — ClausePanel 加证据数量徽标

**Files:**
- Modify: `frontend/src/components/ClausePanel.vue:14-67`

- [ ] **Step 1: 在条款列表项的风险等级标签旁加证据数量徽标**

在 line 41-43（风险等级徽标）之后，角色徽标之前，加入证据数量显示：

```html
        <!-- 证据数量徽标 -->
        <span
          v-if="result.compliance_basis?.length"
          class="text-[11px] px-1.5 py-0.5 rounded-full font-medium text-text-secondary bg-black/5 flex items-center gap-1"
        >
          <span class="w-1 h-1 rounded-full bg-accent/60" />
          {{ result.compliance_basis.length }}条依据
        </span>
```

插入位置：在 `<!-- 角色徽标 -->` 注释行之前。

完整上下文（改动后的 template 关键区域）：

```html
        <span
          v-if="result.risk_level !== '无明显风险'"
          :class="[...]"
        >
          {{ result.risk_level }}风险
        </span>
        <!-- 证据数量徽标 -->
        <span
          v-if="result.compliance_basis?.length"
          class="text-[11px] px-1.5 py-0.5 rounded-full font-medium text-text-secondary bg-black/5 flex items-center gap-1"
        >
          <span class="w-1 h-1 rounded-full bg-accent/60" />
          {{ result.compliance_basis.length }}条依据
        </span>
        <!-- 角色徽标 -->
        <span
          v-if="getPrimaryRole(result.role_checklist)"
          ...
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/ClausePanel.vue
git commit -m "feat: show evidence count badge in clause list items"
```

---

### Task 4: 端到端验证

- [ ] **Step 1: 启动后端**

```bash
cd backend && uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- [ ] **Step 2: 启动前端**

```bash
cd frontend && npm run dev
```

- [ ] **Step 3: 手动验证**

1. 打开 `http://127.0.0.1:5173`
2. 进入一份有条款的合同详情页（如 CT-0001 或 大唐电力合约）
3. 点击"审查结果"Tab，触发审查任务
4. 验证：条款列表项逐条弹出时，有证据的条目显示 "N条依据" 徽标
5. 点击某条结果，右侧 ReviewDetailPanel 展示证据来源详情（标题、相似度、摘要）

- [ ] **Step 4: Commit（如有修复）**
