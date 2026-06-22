# Week 3 后端收尾 — 设计文档

版本：v1.0
日期：2026-06-22
状态：待评审

## 1. 范围与目标

Week 3 后端收尾，聚焦三个模块：审计留痕、人工复核增强、报告导出。前端开发不在本文档范围内。

### 1.1 核心决策

| 决策点 | 选择 |
|---|---|
| 报告格式 | Markdown 简洁版 + Word 完整版 |
| 报告生成方式 | 异步生成 + 存储，支持状态查询和下载 |
| 复核权限 | 分角色校验（法务/采购/财务/管理员） |
| 审计范围 | 复核动作 + 关键机器动作（任务创建/完成/失败 + 报告生成） |
| 架构风格 | 独立服务（AuditService + ReportService），非内联扩展，非事件驱动 |

### 1.2 不做

- 合同创建、条款拆分、知识库索引的审计埋点（本次不做全量操作日志）
- 前端页面
- 用户认证中间件（MVP 阶段信任传入的 reviewer_id）

---

## 2. 审计留痕服务

### 2.1 数据模型（`schemas/audit.py`）

```python
class AuditEventType(str, Enum):
    """审计事件类型枚举。"""
    TASK_CREATED = "task_created"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    REVIEW_RESULT_UPDATED = "review_result_updated"
    CHECKLIST_UPDATED = "checklist_updated"
    REPORT_GENERATED = "report_generated"

class AuditLog(BaseModel):
    """审计日志条目。"""
    id: str                    # audit-{hex}
    event_type: AuditEventType
    entity_type: str           # review_task / review_result / checklist / report
    entity_id: str
    contract_id: Optional[str] # 方便按合同维度查询
    actor_id: str              # 操作人 ID，机器操作为 "system"
    old_value: Optional[dict]  # 变更前值（JSON）
    new_value: Optional[dict]  # 变更后值（JSON）
    note: Optional[str]
    created_at: datetime
```

### 2.2 服务接口（`services/audit_service.py`）

```
log_event(event_type, entity_type, entity_id, contract_id,
          actor_id, old_value, new_value, note) → AuditLog
get_logs(contract_id?, entity_type?, event_type?, actor_id?,
         limit=50, offset=0) → list[AuditLog]
```

### 2.3 存储

`mock/audit_logs.json` — 只追加写入，不修改不删除。线程安全（复用 MockDataStore 的 Lock 机制）。

### 2.4 API 端点

```
GET /api/audit-logs?contract_id=&entity_type=&event_type=&actor_id=&limit=50&offset=0
```

### 2.5 埋点位置

| 事件 | 触发位置 | 触发时机 |
|---|---|---|
| `task_created` | `review_service.create_review_task()` | 审查任务创建成功后 |
| `task_completed` | `review_service.run_review_task()` | 全部条款审查完成 |
| `task_failed` | `review_service.run_review_task()` | 异常捕获后 |
| `review_result_updated` | `review_service.update_review_result()` | PATCH 成功后 |
| `checklist_updated` | `review_service.update_checklist_item()` | PATCH 成功后 |
| `report_generated` | `report_service.generate_report()` | 异步生成完成后 |

---

## 3. 人工复核增强

### 3.1 数据模型变更

**`schemas/review.py` — ReviewResultUpdate**:
```python
class ReviewResultUpdate(BaseModel):
    human_status: str   # 已确认 / 误报 / 需修改 / 已修改
    reviewer_id: str    # 新增：复核人 ID
    note: Optional[str]
```

**`schemas/checklist.py` — ChecklistItemUpdate**:
```python
class ChecklistItemUpdate(BaseModel):
    status: ChecklistStatus  # 待确认 / 已确认 / 需修改 / 不适用
    reviewer_id: str         # 新增：复核人 ID
    note: Optional[str]      # 已有字段，改完生效
```

### 3.2 角色校验规则

| 角色 | user_id | 可复核范围 |
|---|---|---|
| 法务 | USER-001 | `review_result.role_checklist.legal` 非空 / `checklist.role == "legal"` |
| 采购 | USER-002 | `review_result.role_checklist.procurement` 非空 / `checklist.role == "procurement"` |
| 财务 | USER-003 | `review_result.role_checklist.finance` 非空 / `checklist.role == "finance"` |
| 管理员 | USER-004 | 全部 |

校验失败返回 `403 Forbidden` + 提示信息。

### 3.3 PATCH 端点改动

两个 PATCH 端点（`review_results/{id}` 和 `checklists/{item_id}`）增加：
1. 解析 `reviewer_id`
2. 读取关联数据，执行角色校验
3. 校验通过 → 更新数据 → 调用 `audit_service.log_event()`
4. 校验失败 → 返回 403

### 3.4 修复清单 PATCH 遗漏

当前 `checklists/{item_id}` 的 PATCH 实现忽略了 schema 中的 `note` 字段。本次一并修复，`note` 也写入存储。

---

## 4. 报告导出服务

### 4.1 异步生成流程

```
POST /api/contracts/{id}/reports
  {
    "format": "md" | "docx",
    "generated_by": "USER-001"
  }
  → 创建 ReportTask（status=处理中, report_task_id={hex}）
  → 返回 { report_task_id, status: "处理中" }
  → asyncio.create_task(ReportService._generate(report_task_id))

后台 _generate:
  → 读取 contract / clauses / review_results / checklists / audit_logs
  → 按格式生成报告文件
  → 写入 backend/reports/{report_task_id}.md 或 .docx
  → 更新 ReportTask（status=已完成, file_path=...）
  → audit_service.log_event("report_generated")

失败时:
  → 更新 ReportTask（status=失败, error_message=...）

GET /api/reports/{id}
  → 返回 ReportTask 状态

GET /api/reports/{id}/download
  → 返回报告文件（Content-Disposition: attachment）

GET /api/contracts/{id}/reports
  → 返回该合同的所有报告记录
```

### 4.2 数据模型（`schemas/report.py`）

```python
class ReportFormat(str, Enum):
    """报告格式枚举。"""
    MARKDOWN = "md"
    DOCX = "docx"

class ReportStatus(str, Enum):
    """报告状态枚举。"""
    PROCESSING = "处理中"
    COMPLETED = "已完成"
    FAILED = "失败"

class ReportCreate(BaseModel):
    """创建报告请求体。"""
    format: ReportFormat
    generated_by: str

class ReportTaskResponse(BaseModel):
    """报告任务响应。"""
    id: str
    contract_id: str
    format: ReportFormat
    status: ReportStatus
    file_path: Optional[str]
    error_message: Optional[str]
    generated_by: str
    created_at: datetime
    updated_at: datetime
```

### 4.3 报告内容

**Markdown 简洁版**（单文件，~2 页 A4）：

```
# 合同审查报告（简版）

## 合同概况
- 名称、类型、大宗商品品类、相对方、审查日期

## 风险统计
- 条款总数 / 高风险 N / 中风险 N / 低风险 N / 无明显风险 N

## 重点风险（高风险条款）
- 条款编号、条款类型、风险类型、问题说明、修改建议

## 角色清单摘要
- 法务待确认 N 项 / 采购待确认 N 项 / 财务待确认 N 项

## 证据来源
- 引用的知识文档列表（名称 + 类型）
```

**Word 完整版**（`python-docx`，含页眉页脚）：

```
1. 封面（合同名称 + 生成日期 + 系统名称）
2. 合同概况（完整元数据表）
3. 风险统计（汇总表 + 按等级分布）
4. 逐条审查明细
   - 条款编号 / 原文 / 条款类型
   - 风险等级 / 风险类型 / 问题说明
   - 修改建议 / 建议改写文本
   - 证据来源：标题 + 摘要 + 相似度分数
5. 角色审查清单
   - 法务（全部列表项）
   - 采购（全部列表项）
   - 财务（全部列表项）
6. 人工复核记录
   - 来自 audit_logs 中的人为操作
7. 证据来源清单（知识文档索引）
```

### 4.4 API 端点

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/contracts/{id}/reports` | 创建报告异步生成任务 |
| GET | `/api/reports/{id}` | 查询报告任务状态 |
| GET | `/api/reports/{id}/download` | 下载报告文件 |
| GET | `/api/contracts/{id}/reports` | 该合同的所有报告记录 |

---

## 5. 文件变更清单

### 新增文件

```
backend/app/
  schemas/audit.py
  schemas/report.py
  services/audit_service.py
  services/report_service.py
  api/audit.py
  api/report.py
backend/
  reports/                          # 空目录，报告文件存储
```

### 修改文件

```
backend/app/
  main.py                           # 注册 audit / report 路由
  schemas/review.py                 # ReviewResultUpdate 增加 reviewer_id
  schemas/checklist.py              # ChecklistItemUpdate 增加 reviewer_id
  api/review.py                     # PATCH 端点：角色校验 + 审计埋点 + note 修复
  services/review_service.py        # 关键操作处增加 audit 埋点
```

### 不修改

- `mock/data.py` — MockDataStore 已支持泛型 insert，无需改动
- `mock/seed.py` — audit_logs 和 report_tasks 为空表，不需种子数据
- `rag/engine.py` / `services/knowledge_service.py` — 不在本周范围
- `services/contract_service.py` — 不在本周审计范围
- `schemas/contract.py` / `schemas/clause.py` / `schemas/knowledge.py` — 不涉及

---

## 6. 测试要点

1. **审计日志**
   - 创建审查任务 → 生成 `task_created` 日志
   - 审查完成 → 生成 `task_completed` 日志
   - 审查失败 → 生成 `task_failed` 日志（模拟异常）
   - PATCH 复核结果 → 生成 `review_result_updated` 日志（含 old/new value）
   - PATCH 清单项 → 生成 `checklist_updated` 日志
   - 报告生成 → 生成 `report_generated` 日志
   - 查询接口支持按 contract_id / event_type / actor_id 筛选

2. **角色校验**
   - 法务可复核关联 legal 清单的结果
   - 法务不可复核仅有 procurement 清单的结果（403）
   - 管理员可复核任意结果

3. **报告生成**
   - POST 后立即返回 ReportTask（状态=处理中）
   - 生成完成后状态变为已完成，file_path 可访问
   - 下载接口返回正确 Content-Type
   - 生成失败时状态变为失败，error_message 非空
   - Markdown 报告包含所有必需章节
   - Word 报告用 python-docx 生成，包含封面和分页

4. **回归**
   - 现有 SSE 流式审查不受影响
   - 现有合同 CRUD 不受影响
   - 现有知识库接口不受影响
