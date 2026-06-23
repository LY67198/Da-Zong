# RAG 证据 SSE 实时展示 — 设计规格

**日期:** 2026-06-23
**状态:** 已确认

## 背景

当前审查流程中，RAG 检索的证据（`compliance_basis`）在 SSE `clause_completed` 事件中被省略，前端 store 写死为空数组。用户只有在审查任务全部完成后，通过 REST API 拉取完整结果才能看到证据来源。这导致 SSE 流式体验不明显——用户看不到 RAG 的实际工作成果。

## 目标

将 RAG 检索证据通过 SSE 实时推送，让用户在审查进行中就能看到每条条款检索到的知识库证据来源。

## 设计

### 数据流

```
RAG 检索 → LLM 审查 → 持久化（含 compliance_basis）
                              ↓
                   clause_completed SSE 事件（新增 compliance_basis 字段）
                              ↓
                   前端 store 接收 → ClausePanel 证据徽标 → ReviewDetailPanel 详情
```

### 改动清单

#### 1. 后端 — `review_service.py`

`clause_completed` SSE 事件负载新增 `compliance_basis` 字段（line ~742）：

```python
await sse_manager.publish(task_id, "clause_completed", {
    "clause_id": clause["id"],
    "clause_no": clause["clause_no"],
    "review_result_id": result["id"],
    "risk_level": primary["risk_level"],
    "risk_type": primary["risk_type"],
    "issue_summary": primary["issue_summary"],
    "suggestion": primary["suggestion"],
    "suggested_text": primary["suggested_text"],
    "compliance_basis": [e.model_dump(mode="json") for e in evidence],  # 新增
})
```

证据数据在推送前已存在于 `result` 变量中（line 708），无需额外计算。

#### 2. 前端 Store — `stores/review.js`

`onClauseCompleted` 回调中，`compliance_basis` 从 SSE 数据读取，不再写死空数组：

```js
compliance_basis: data.compliance_basis || [],
```

#### 3. 前端组件 — `ClausePanel.vue`

条款列表项新增证据数量徽标。在风险等级标签旁边显示检索到的证据来源数量（如 "3条证据"），点击条款后在 ReviewDetailPanel 查看详情。

ReviewDetailPanel 已有的证据展示区域（`compliance_basis` 循环渲染）无需改动。

### 涉及文件

| 文件 | 改动 |
|---|---|
| `backend/app/services/review_service.py` | `clause_completed` 事件加 `compliance_basis` 字段 |
| `frontend/src/stores/review.js` | `onClauseCompleted` 从 SSE 数据取 `compliance_basis` |
| `frontend/src/components/ClausePanel.vue` | 列表项加证据数量徽标 |

### 验证要点

- 启动审查任务后，条款列表中的结果项应显示证据来源数量
- 点击某条结果，右侧详情面板应展示证据来源的标题、相似度和摘要
- 审查完成后 REST API 拉取的数据应覆盖 SSE 数据（保持现有行为不变）
