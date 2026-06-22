# Week 3 后端收尾 — 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现审计留痕、人工复核增强、报告导出三个后端模块，完成 Week 3 后端收尾。

**Architecture:** 新增独立的 AuditService 和 ReportService，通过 MockDataStore 持久化审计日志和报告任务。在现有 PATCH 端点上增加角色校验和审计埋点。报告采用异步生成 + 文件存储模式。

**Tech Stack:** Python 3.13, FastAPI, Pydantic v2, python-docx, MockDataStore (JSON)

**Source spec:** `docs/superpowers/specs/2026-06-22-week3-backend-design.md`

---

## File Structure

```
创建:
  backend/app/schemas/audit.py        — AuditLog, AuditEventType 模型
  backend/app/schemas/report.py       — ReportTask, ReportFormat 模型
  backend/app/services/audit_service.py — 审计日志写入/查询
  backend/app/services/report_service.py — Markdown/Word 报告异步生成
  backend/app/api/audit.py            — GET /api/audit-logs
  backend/app/api/report.py           — POST/GET /api/reports 和下载
  backend/reports/                    — 报告文件存储目录

修改:
  backend/app/schemas/review.py       — ReviewResultUpdate 增加 reviewer_id
  backend/app/schemas/checklist.py    — ChecklistItemUpdate 增加 reviewer_id
  backend/app/api/review.py           — PATCH 端点：角色校验 + 审计埋点 + note 修复
  backend/app/services/review_service.py — 6 处 audit 埋点 + 角色校验逻辑
  backend/app/main.py                 — 注册 audit / report 路由
```

---

### Task 1: 审计日志数据模型

**Files:**
- Create: `backend/app/schemas/audit.py`

- [ ] **Step 1: 创建 AuditEventType 枚举和 AuditLog 模型**

```python
"""审计日志数据模型 — 审查操作的可追溯记录。

记录人工复核和关键机器动作，只追加不修改不删除，
支持按合同、实体类型、事件类型、操作人等维度筛选。
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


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
    id: str = Field(..., description="日志唯一标识 audit-{hex}")
    event_type: AuditEventType = Field(..., description="事件类型")
    entity_type: str = Field(..., description="关联实体类型: review_task/review_result/checklist/report")
    entity_id: str = Field(..., description="关联实体 ID")
    contract_id: Optional[str] = Field(None, description="所属合同 ID，方便按合同维度查询")
    actor_id: str = Field(..., description="操作人 ID，机器操作为 system")
    old_value: Optional[dict] = Field(None, description="变更前的值")
    new_value: Optional[dict] = Field(None, description="变更后的值")
    note: Optional[str] = Field(None, description="备注")
    created_at: str = Field("", description="记录时间 ISO 8601")
```

- [ ] **Step 2: 验证 AuditLog 可以实例化**

Run: `cd backend && uv run python -c "from app.schemas.audit import AuditLog, AuditEventType; a = AuditLog(id='audit-TEST', event_type=AuditEventType.TASK_CREATED, entity_type='review_task', entity_id='rt-1', actor_id='system'); print(a.model_dump())"`
Expected: 打印完整 JSON，`event_type` 值为 `"task_created"`

- [ ] **Step 3: Commit**

```bash
git add backend/app/schemas/audit.py
git commit -m "feat: 审计日志数据模型 — AuditLog + AuditEventType"
```

---

### Task 2: 审计服务

**Files:**
- Create: `backend/app/services/audit_service.py`

- [ ] **Step 1: 创建 AuditService 类**

```python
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

    # 表名常量
    TABLE = "audit_logs"

    def log_event(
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
        item = store.insert(self.TABLE, {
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

    def get_logs(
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
        items = store.all(self.TABLE)

        # 筛选
        if contract_id:
            items = [i for i in items if i.get("contract_id") == contract_id]
        if entity_type:
            items = [i for i in items if i.get("entity_type") == entity_type]
        if event_type:
            items = [i for i in items if i.get("event_type") == event_type]
        if actor_id:
            items = [i for i in items if i.get("actor_id") == actor_id]

        # 按创建时间倒序
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)

        # 分页
        items = items[offset:offset + limit]

        return [AuditLog(**item) for item in items]


# 全局审计服务单例
audit_service = AuditService()
```

- [ ] **Step 2: 验证服务可用**

Run: `cd backend && uv run python -c "
from app.services.audit_service import audit_service
from app.schemas.audit import AuditEventType
log = audit_service.log_event(AuditEventType.TASK_CREATED, 'review_task', 'rt-test', 'system', contract_id='CT-0001')
print(log.model_dump())
logs = audit_service.get_logs(contract_id='CT-0001')
print(f'Found {len(logs)} logs')
"`
Expected: 打印创建的日志和 `Found 1 logs`（或更多，取决于之前是否有数据）

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/audit_service.py
git commit -m "feat: 审计日志服务 — 只追加写入 + 多维筛选查询"
```

---

### Task 3: 审计日志查询 API

**Files:**
- Create: `backend/app/api/audit.py`

- [ ] **Step 1: 创建审计日志查询路由**

```python
"""审计日志 API 路由 — 查询审查操作的追溯记录。"""

from typing import Optional

from fastapi import APIRouter, Query

from app.schemas.audit import AuditLog
from app.services.audit_service import audit_service

router = APIRouter(tags=["audit"])


@router.get("/api/audit-logs", response_model=list[AuditLog])
def get_audit_logs(
    contract_id: Optional[str] = Query(None, description="按合同 ID 筛选"),
    entity_type: Optional[str] = Query(None, description="按实体类型筛选：review_task/review_result/checklist/report"),
    event_type: Optional[str] = Query(None, description="按事件类型筛选"),
    actor_id: Optional[str] = Query(None, description="按操作人 ID 筛选"),
    limit: int = Query(50, ge=1, le=200, description="返回条数上限"),
    offset: int = Query(0, ge=0, description="跳过条数"),
) -> list[AuditLog]:
    """查询审计日志，支持按合同、实体类型、事件类型、操作人多维筛选。"""
    return audit_service.get_logs(
        contract_id=contract_id,
        entity_type=entity_type,
        event_type=event_type,
        actor_id=actor_id,
        limit=limit,
        offset=offset,
    )
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/api/audit.py
git commit -m "feat: 审计日志查询 API — GET /api/audit-logs"
```

---

### Task 4: 报告数据模型

**Files:**
- Create: `backend/app/schemas/report.py`

- [ ] **Step 1: 创建 ReportFormat、ReportStatus 枚举和请求/响应模型**

```python
"""报告导出数据模型 — 异步报告生成任务的数据结构。"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ReportFormat(str, Enum):
    """报告格式枚举。"""
    MARKDOWN = "md"
    DOCX = "docx"


class ReportStatus(str, Enum):
    """报告任务状态枚举。"""
    PROCESSING = "处理中"
    COMPLETED = "已完成"
    FAILED = "失败"


class ReportCreate(BaseModel):
    """创建报告生成任务的请求体。"""
    format: ReportFormat = Field(..., description="报告格式：md 或 docx")
    generated_by: str = Field(..., description="操作人 ID")


class ReportTaskResponse(BaseModel):
    """报告任务响应体。"""
    id: str = Field(..., description="报告任务唯一标识 rpt-{hex}")
    contract_id: str = Field(..., description="关联合同 ID")
    format: ReportFormat = Field(..., description="报告格式")
    status: ReportStatus = Field(..., description="任务状态")
    file_path: Optional[str] = Field(None, description="生成后的文件路径")
    error_message: Optional[str] = Field(None, description="失败原因")
    generated_by: str = Field(..., description="操作人 ID")
    created_at: str = Field("", description="创建时间 ISO 8601")
    updated_at: str = Field("", description="最后更新时间 ISO 8601")
```

- [ ] **Step 2: 验证模型**

Run: `cd backend && uv run python -c "from app.schemas.report import ReportCreate, ReportTaskResponse, ReportFormat; r = ReportCreate(format=ReportFormat.MARKDOWN, generated_by='USER-001'); print(r.model_dump())"`
Expected: `{'format': 'md', 'generated_by': 'USER-001'}`

- [ ] **Step 3: Commit**

```bash
git add backend/app/schemas/report.py
git commit -m "feat: 报告数据模型 — ReportCreate + ReportTaskResponse"
```

---

### Task 5: 报告导出服务

**Files:**
- Create: `backend/app/services/report_service.py`
- Create: `backend/reports/` (空目录)

- [ ] **Step 1: 创建 reports 目录**

```bash
mkdir -p backend/reports
```

- [ ] **Step 2: 创建 ReportService 类**

```python
"""报告导出服务 — 异步生成 Markdown 和 Word 审查报告。

POST 创建报告任务后立即返回（status=处理中），
后台 asyncio.task 异步生成报告文件，完成后更新任务状态。
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.core.config import settings
from app.mock.data import store
from app.schemas.report import ReportTaskResponse, ReportFormat, ReportStatus
from app.schemas.audit import AuditEventType
from app.services.audit_service import audit_service


# 报告存储目录
REPORTS_DIR = Path(__file__).parent.parent.parent / "reports"


class ReportService:
    """报告异步生成服务。

    生成 Markdown 简洁版（~2 页）或 Word 完整版（含封面和分页）。
    报告文件存储到 backend/reports/ 目录。
    """

    TABLE = "report_tasks"

    def create_report_task(self, contract_id: str, format: ReportFormat, generated_by: str) -> ReportTaskResponse:
        """创建报告生成任务，立即返回任务状态（处理中）。

        Args:
            contract_id: 合同 ID
            format: 报告格式
            generated_by: 操作人 ID

        Returns:
            新创建的报告任务
        """
        task = store.insert(self.TABLE, {
            "contract_id": contract_id,
            "format": format.value,
            "status": ReportStatus.PROCESSING.value,
            "file_path": None,
            "error_message": None,
            "generated_by": generated_by,
        })
        return ReportTaskResponse(**task)

    def get_report_task(self, task_id: str) -> Optional[ReportTaskResponse]:
        """查询报告任务状态。

        Args:
            task_id: 报告任务 ID

        Returns:
            报告任务，不存在时返回 None
        """
        task = store.get(self.TABLE, task_id)
        return ReportTaskResponse(**task) if task else None

    def get_contract_reports(self, contract_id: str) -> list[ReportTaskResponse]:
        """查询合同的所有报告任务。

        Args:
            contract_id: 合同 ID

        Returns:
            报告任务列表
        """
        items = store.find(self.TABLE, "contract_id", contract_id)
        return [ReportTaskResponse(**item) for item in items]

    # ── 异步生成入口 ──

    async def generate_report(self, task_id: str) -> None:
        """后台异步生成报告并更新任务状态。

        生成成功：更新 status=已完成, file_path
        生成失败：更新 status=失败, error_message

        Args:
            task_id: 报告任务 ID
        """
        task = store.get(self.TABLE, task_id)
        if not task:
            return

        contract_id = task["contract_id"]
        format = ReportFormat(task["format"])

        try:
            # 确保报告目录存在
            REPORTS_DIR.mkdir(parents=True, exist_ok=True)

            if format == ReportFormat.MARKDOWN:
                file_path = REPORTS_DIR / f"{task_id}.md"
                self._generate_markdown(contract_id, file_path)
            else:
                file_path = REPORTS_DIR / f"{task_id}.docx"
                self._generate_docx(contract_id, file_path)

            store.update(self.TABLE, task_id, {
                "status": ReportStatus.COMPLETED.value,
                "file_path": str(file_path),
            })

            # ── 审计埋点 ──
            audit_service.log_event(
                event_type=AuditEventType.REPORT_GENERATED,
                entity_type="report",
                entity_id=task_id,
                actor_id=task["generated_by"],
                contract_id=contract_id,
                note=f"格式: {task['format']}",
            )

        except Exception as e:
            store.update(self.TABLE, task_id, {
                "status": ReportStatus.FAILED.value,
                "error_message": str(e),
            })

    # ── Markdown 报告生成 ──

    def _generate_markdown(self, contract_id: str, file_path: Path) -> None:
        """生成 Markdown 简洁版报告（~2 页）。

        包含：合同概况、风险统计、高风险条款、角色清单摘要、证据来源。

        Args:
            contract_id: 合同 ID
            file_path: 输出文件路径
        """
        contract = store.get("contracts", contract_id)
        clauses = store.find("clauses", "contract_id", contract_id)
        results = store.find("review_results", "contract_id", contract_id)
        checklists = store.find("checklists", "contract_id", contract_id)

        # ── 统计数据 ──
        high = sum(1 for r in results if r.get("risk_level") == "高")
        medium = sum(1 for r in results if r.get("risk_level") == "中")
        low = sum(1 for r in results if r.get("risk_level") == "低")
        none_count = sum(1 for r in results if r.get("risk_level") == "无明显风险")

        # ── 角色清单统计 ──
        legal_count = sum(1 for c in checklists if c.get("role") == "legal" and c.get("status") == "待确认")
        procurement_count = sum(1 for c in checklists if c.get("role") == "procurement" and c.get("status") == "待确认")
        finance_count = sum(1 for c in checklists if c.get("role") == "finance" and c.get("status") == "待确认")

        # ── 证据来源 ──
        titles_seen = set()
        for r in results:
            for e in r.get("compliance_basis", []):
                titles_seen.add(e.get("source_title", ""))

        lines = [
            f"# 合同审查报告（简版）",
            "",
            f"> 生成日期：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
            "",
            "## 合同概况",
            "",
            f"- **合同名称**：{contract.get('title', '')}",
            f"- **合同类型**：{contract.get('contract_type', '')}",
            f"- **大宗商品品类**：{contract.get('commodity_type', '')}",
            f"- **合同相对方**：{contract.get('counterparty', '')}",
            f"- **审查日期**：{datetime.now().strftime('%Y-%m-%d')}",
            "",
            "## 风险统计",
            "",
            f"| 指标 | 数量 |",
            f"|---|---|",
            f"| 条款总数 | {len(clauses)} |",
            f"| 高风险 | {high} |",
            f"| 中风险 | {medium} |",
            f"| 低风险 | {low} |",
            f"| 无明显风险 | {none_count} |",
            "",
            "## 重点风险（高风险条款）",
            "",
        ]

        high_results = [r for r in results if r.get("risk_level") == "高"]
        if high_results:
            for r in high_results:
                lines.append(f"### {r.get('risk_type', '')}")
                lines.append("")
                lines.append(f"- **条款类型**：{r.get('clause_type', '')}")
                lines.append(f"- **问题说明**：{r.get('issue_summary', '')}")
                lines.append(f"- **修改建议**：{r.get('suggestion', '')}")
                if r.get("suggested_text"):
                    lines.append(f"- **建议改写**：{r.get('suggested_text', '')}")
                lines.append("")
        else:
            lines.append("无高风险条款。")
            lines.append("")

        lines.extend([
            "## 角色清单摘要",
            "",
            f"- **法务**：{legal_count} 项待确认",
            f"- **采购**：{procurement_count} 项待确认",
            f"- **财务**：{finance_count} 项待确认",
            "",
            "## 证据来源",
            "",
        ])

        if titles_seen:
            for title in sorted(titles_seen):
                lines.append(f"- {title}")
        else:
            lines.append("未引用知识库证据。")

        lines.append("")
        file_path.write_text("\n".join(lines), encoding="utf-8")

    # ── Word 报告生成 ──

    def _generate_docx(self, contract_id: str, file_path: Path) -> None:
        """生成 Word 完整版报告（含封面、目录、完整明细）。

        结构：封面 → 合同概况 → 风险统计 → 逐条审查明细 →
              角色审查清单 → 人工复核记录 → 证据来源清单。

        Args:
            contract_id: 合同 ID
            file_path: 输出文件路径
        """
        from docx import Document
        from docx.shared import Pt, Inches, RGBColor, Cm
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.enum.table import WD_TABLE_ALIGNMENT

        contract = store.get("contracts", contract_id)
        results = store.find("review_results", "contract_id", contract_id)
        clauses = store.find("clauses", "contract_id", contract_id)
        checklists = store.find("checklists", "contract_id", contract_id)
        audit_logs = store.find("audit_logs", "contract_id", contract_id)

        doc = Document()

        # 设置默认字体
        style = doc.styles["Normal"]
        font = style.font
        font.name = "SimSun"
        font.size = Pt(11)

        # ── 1. 封面 ──
        for _ in range(6):
            doc.add_paragraph("")
        title = doc.add_paragraph("合同审查报告")
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title_run = title.runs[0] if title.runs else title.add_run("合同审查报告")
        title.runs[0].font.size = Pt(26)
        title.runs[0].bold = True

        subtitle = doc.add_paragraph(f"{contract.get('title', '')}")
        subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
        subtitle.runs[0].font.size = Pt(16) if subtitle.runs else subtitle.add_run("").runs[0]
        if not subtitle.runs:
            subtitle.add_run(contract.get('title', '')).font.size = Pt(16)

        doc.add_paragraph("")
        info = doc.add_paragraph(
            f"生成日期：{datetime.now().strftime('%Y-%m-%d')}\n"
            f"系统：大宗商品交易合同风险审查系统"
        )
        info.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_page_break()

        # ── 2. 合同概况 ──
        doc.add_heading("1. 合同概况", level=1)
        table = doc.add_table(rows=5, cols=2, style="Table Grid")
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        fields = [
            ("合同名称", contract.get("title", "")),
            ("合同类型", contract.get("contract_type", "")),
            ("大宗商品品类", contract.get("commodity_type", "")),
            ("合同相对方", contract.get("counterparty", "")),
            ("合同状态", contract.get("status", "")),
        ]
        for i, (label, value) in enumerate(fields):
            table.cell(i, 0).text = label
            table.cell(i, 1).text = value

        doc.add_page_break()

        # ── 3. 风险统计 ──
        doc.add_heading("2. 风险统计", level=1)
        high = sum(1 for r in results if r.get("risk_level") == "高")
        medium = sum(1 for r in results if r.get("risk_level") == "中")
        low = sum(1 for r in results if r.get("risk_level") == "低")
        none_count = sum(1 for r in results if r.get("risk_level") == "无明显风险")

        stat_table = doc.add_table(rows=6, cols=2, style="Table Grid")
        stat_table.alignment = WD_TABLE_ALIGNMENT.CENTER
        stats = [
            ("条款总数", str(len(clauses))),
            ("高风险", str(high)),
            ("中风险", str(medium)),
            ("低风险", str(low)),
            ("无明显风险", str(none_count)),
            ("审查完成时间", datetime.now().strftime("%Y-%m-%d %H:%M")),
        ]
        for i, (label, value) in enumerate(stats):
            stat_table.cell(i, 0).text = label
            stat_table.cell(i, 1).text = value

        doc.add_page_break()

        # ── 4. 逐条审查明细 ──
        doc.add_heading("3. 逐条审查明细", level=1)
        for r in results:
            clause = next((c for c in clauses if c["id"] == r.get("clause_id")), {})
            doc.add_heading(f"条款 {clause.get('clause_no', '?')} — {r.get('clause_type', '')}", level=2)

            detail_table = doc.add_table(rows=7, cols=2, style="Table Grid")
            detail_fields = [
                ("条款原文", clause.get("original_text", "")),
                ("风险等级", r.get("risk_level", "")),
                ("风险类型", r.get("risk_type", "")),
                ("问题说明", r.get("issue_summary", "")),
                ("修改建议", r.get("suggestion", "")),
                ("建议改写文本", r.get("suggested_text", "")),
                ("人工复核状态", r.get("human_status", "未复核")),
            ]
            for i, (label, value) in enumerate(fields):
                detail_table.cell(i, 0).text = label
                detail_table.cell(i, 1).text = value

            # 证据来源
            doc.add_paragraph("")
            doc.add_paragraph("证据来源：")
            for evidence in r.get("compliance_basis", []):
                doc.add_paragraph(
                    f"- [{evidence.get('source_type', '')}] {evidence.get('source_title', '')} "
                    f"(相似度: {evidence.get('similarity', 0):.2f})"
                )
            doc.add_paragraph("")

        doc.add_page_break()

        # ── 5. 角色审查清单 ──
        doc.add_heading("4. 角色审查清单", level=1)
        for role_key, role_label in [("legal", "法务"), ("procurement", "采购"), ("finance", "财务")]:
            doc.add_heading(role_label, level=2)
            role_items = [c for c in checklists if c.get("role") == role_key]
            if role_items:
                for item in role_items:
                    status = item.get("status", "")
                    doc.add_paragraph(f"- [{status}] {item.get('item', '')}")
            else:
                doc.add_paragraph("无待确认事项。")

        doc.add_page_break()

        # ── 6. 人工复核记录 ──
        doc.add_heading("5. 人工复核记录", level=1)
        human_actions = [
            a for a in audit_logs
            if a.get("event_type") in ("review_result_updated", "checklist_updated")
        ]
        if human_actions:
            for action in human_actions:
                doc.add_paragraph(
                    f"- [{action.get('created_at', '')}] "
                    f"操作人：{action.get('actor_id', '')} | "
                    f"类型：{action.get('event_type', '')} | "
                    f"备注：{action.get('note', '')}"
                )
        else:
            doc.add_paragraph("暂无人工复核记录。")

        doc.add_page_break()

        # ── 7. 证据来源清单 ──
        doc.add_heading("6. 证据来源清单", level=1)
        kd_docs = store.all("knowledge_documents")
        if kd_docs:
            for kd in kd_docs:
                doc.add_paragraph(f"- [{kd.get('source_type', '')}] {kd.get('title', '')}")
        else:
            doc.add_paragraph("无已索引的知识文档。")

        # 保存
        doc.save(str(file_path))


# 全局报告服务单例
report_service = ReportService()
```

- [ ] **Step 2: 验证报告服务可导入**

Run: `cd backend && uv run python -c "from app.services.report_service import report_service; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/report_service.py backend/reports/
git commit -m "feat: 报告导出服务 — Markdown + Word 异步生成"
```

---

### Task 6: 报告 API 路由

**Files:**
- Create: `backend/app/api/report.py`

- [ ] **Step 1: 创建报告 API 路由**

```python
"""报告 API 路由 — 异步报告生成、状态查询和文件下载。"""

import asyncio

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.schemas.report import ReportCreate, ReportTaskResponse
from app.services.report_service import report_service

router = APIRouter(tags=["report"])


@router.post("/api/contracts/{contract_id}/reports", response_model=ReportTaskResponse, status_code=202)
async def create_report(contract_id: str, data: ReportCreate) -> ReportTaskResponse:
    """创建报告生成任务（异步），返回任务 ID 和状态。

    后台异步生成报告文件，通过 GET /api/reports/{id} 查询进度，
    完成后通过 GET /api/reports/{id}/download 下载。

    Args:
        contract_id: 合同唯一标识
        data: 包含 format 和 generated_by 的请求体
    """
    # 验证合同存在
    from app.mock.data import store
    contract = store.get("contracts", contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="合同不存在")

    task = report_service.create_report_task(contract_id, data.format, data.generated_by)

    # 后台异步生成
    asyncio.create_task(report_service.generate_report(task.id))

    return task


@router.get("/api/reports/{task_id}", response_model=ReportTaskResponse)
def get_report_task(task_id: str) -> ReportTaskResponse:
    """查询报告任务状态。

    Args:
        task_id: 报告任务唯一标识
    """
    task = report_service.get_report_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="报告任务不存在")
    return task


@router.get("/api/reports/{task_id}/download")
def download_report(task_id: str) -> FileResponse:
    """下载已生成的报告文件。

    仅当任务状态为"已完成"时可下载。

    Args:
        task_id: 报告任务唯一标识
    """
    task = report_service.get_report_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="报告任务不存在")
    if task.status.value != "已完成":
        raise HTTPException(status_code=400, detail=f"报告尚未生成完成，当前状态：{task.status.value}")
    if not task.file_path:
        raise HTTPException(status_code=500, detail="报告文件路径缺失")

    import os
    filename = f"合同审查报告.{task.format.value}"
    media_type = "text/markdown" if task.format.value == "md" else \
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    return FileResponse(
        path=task.file_path,
        media_type=media_type,
        filename=filename,
    )


@router.get("/api/contracts/{contract_id}/reports", response_model=list[ReportTaskResponse])
def get_contract_reports(contract_id: str) -> list[ReportTaskResponse]:
    """查询合同的所有报告生成记录。

    Args:
        contract_id: 合同唯一标识
    """
    return report_service.get_contract_reports(contract_id)
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/api/report.py
git commit -m "feat: 报告 API — POST 创建 + GET 状态/下载/列表"
```

---

### Task 7: 更新审查相关 Schema（增加 reviewer_id）

**Files:**
- Modify: `backend/app/schemas/review.py`
- Modify: `backend/app/schemas/checklist.py`

- [ ] **Step 1: ReviewResultUpdate 增加 reviewer_id**

Edit `backend/app/schemas/review.py`，将 `ReviewResultUpdate` 类替换为：

```python
class ReviewResultUpdate(BaseModel):
    """人工复核更新请求体。"""
    human_status: str = Field(..., description="人工复核标记：已确认/误报/需修改/已修改")
    reviewer_id: str = Field(..., description="复核人 ID")
    note: Optional[str] = Field(None, description="复核备注")
```

- [ ] **Step 2: ChecklistItemUpdate 增加 reviewer_id**

Edit `backend/app/schemas/checklist.py`，将 `ChecklistItemUpdate` 类替换为：

```python
class ChecklistItemUpdate(BaseModel):
    """清单项复核更新请求体。"""
    status: ChecklistStatus = Field(..., description="更新后的复核状态")
    reviewer_id: str = Field(..., description="复核人 ID")
    note: Optional[str] = Field(None, description="复核备注")
```

- [ ] **Step 3: 验证 schema 变更**

Run: `cd backend && uv run python -c "
from app.schemas.review import ReviewResultUpdate
r = ReviewResultUpdate(human_status='已确认', reviewer_id='USER-001', note='没问题')
print(r.model_dump())
from app.schemas.checklist import ChecklistItemUpdate, ChecklistStatus
c = ChecklistItemUpdate(status=ChecklistStatus.CONFIRMED, reviewer_id='USER-001')
print(c.model_dump())
"`
Expected: 两个 Pydantic 模型正常实例化

- [ ] **Step 4: Commit**

```bash
git add backend/app/schemas/review.py backend/app/schemas/checklist.py
git commit -m "feat: ReviewResultUpdate/ChecklistItemUpdate 增加 reviewer_id 字段"
```

---

### Task 8: 更新审查服务 + API PATCH 端点（角色校验 + 审计埋点）

**Files:**
- Modify: `backend/app/services/review_service.py`
- Modify: `backend/app/api/review.py`

> 注：服务层和 API 层的改动相互依赖（函数签名变更），必须在同一个 commit 中完成。

- [ ] **Step 1: 服务层 — 增加 import**

在 `review_service.py` 文件头部 import 区域，`from app.services.sse_service import sse_manager` 之后添加：

```python
from app.services.audit_service import audit_service
from app.schemas.audit import AuditEventType
```

- [ ] **Step 2: 服务层 — 增加角色校验函数**

在 `_classify_default_risk` 函数之后、`create_review_task` 函数之前，添加：

```python
def _check_role_permission(reviewer_id: str, entity: dict, entity_type: str) -> None:
    """校验操作人是否有权限复核该实体，无权限时抛出 PermissionError。

    法务 (USER-001): 只可复核关联 legal 清单的结果/清单项
    采购 (USER-002): 只可复核关联 procurement 清单的结果/清单项
    财务 (USER-003): 只可复核关联 finance 清单的结果/清单项
    管理员 (USER-004): 可复核全部

    Args:
        reviewer_id: 操作人 ID
        entity: 待复核的实体数据（review_result 或 checklist）
        entity_type: 实体类型 "review_result" 或 "checklist"

    Raises:
        PermissionError: 操作人无权限
    """
    if reviewer_id == "USER-004":
        return  # 管理员可复核全部

    user = store.get("users", reviewer_id)
    if not user:
        raise PermissionError(f"操作人 {reviewer_id} 不存在")

    user_role = user.get("role", "")
    role_to_user_id = {"legal": "USER-001", "procurement": "USER-002", "finance": "USER-003"}

    if reviewer_id != role_to_user_id.get(user_role):
        raise PermissionError(f"操作人 {reviewer_id} 的角色 {user_role} 与预设 ID 不匹配")

    if entity_type == "review_result":
        role_checklist = entity.get("role_checklist", {})
        if not role_checklist.get(user_role):
            raise PermissionError(f"操作人 {reviewer_id}（{user_role}）无权限复核该审查结果")
    elif entity_type == "checklist":
        entity_role = entity.get("role", "")
        if entity_role != user_role:
            raise PermissionError(f"操作人 {reviewer_id}（{user_role}）无权限复核该清单项（{entity_role}）")
```

- [ ] **Step 3: 服务层 — create_review_task 增加审计埋点**

在 `create_review_task` 函数中，`return ReviewTaskResponse(**task)` 之前插入：

```python
    # ── 审计埋点 ──
    audit_service.log_event(
        event_type=AuditEventType.TASK_CREATED,
        entity_type="review_task",
        entity_id=task["id"],
        actor_id="system",
        contract_id=contract_id,
        new_value={"total_clauses": len(clauses)},
    )
```

- [ ] **Step 4: 服务层 — run_review_task 增加异常处理和审计埋点**

将 `contract_id = task["contract_id"]` 移到 try 块之前，然后把函数其余逻辑包裹在 try/except 中。

具体修改：
1. 将第 459 行 `contract_id: str = task["contract_id"]` 保持不变但确保它在 try 之前
2. 从 `clauses = sorted(...)` 开始到函数末尾的 `sse_manager.publish("task_completed", ...)` 全部包裹进 try 块
3. 在正常完成路径（`store.update("contracts", contract_id, {"status": "审查完成"})` 之前）添加审计埋点
4. 添加 except 块

try 块内，在 `store.update("contracts", contract_id, {"status": "审查完成"})` 之前插入：

```python
    # ── 审计埋点：审查完成 ──
    audit_service.log_event(
        event_type=AuditEventType.TASK_COMPLETED,
        entity_type="review_task",
        entity_id=task_id,
        actor_id="system",
        contract_id=contract_id,
        new_value={"high_risk_count": high, "medium_risk_count": medium, "low_risk_count": low},
    )
```

在函数末尾（原有的 `await sse_manager.publish(task_id, "task_completed", ...)` 之后）添加 except：

```python
    except Exception as e:
        store.update("review_tasks", task_id, {"status": ReviewTaskStatus.FAILED})
        store.update("contracts", contract_id, {"status": "审查失败"})
        audit_service.log_event(
            event_type=AuditEventType.TASK_FAILED,
            entity_type="review_task",
            entity_id=task_id,
            actor_id="system",
            contract_id=contract_id,
            note=str(e),
        )
        await sse_manager.publish(task_id, "task_failed", {
            "task_id": task_id,
            "error": str(e),
        })
```

- [ ] **Step 5: 服务层 — 重写 update_review_result（含角色校验 + 审计）**

用以下代码替换原有的 `update_review_result` 函数：

```python
def update_review_result(
    result_id: str,
    human_status: str,
    reviewer_id: str,
    note: Optional[str] = None,
) -> Optional[ReviewResultResponse]:
    """更新审查结果的人工复核状态（含角色权限校验和审计埋点）。

    Args:
        result_id: 审查结果唯一标识
        human_status: 人工复核标记（已确认/误报/需修改/已修改）
        reviewer_id: 复核人 ID
        note: 可选复核备注

    Returns:
        更新后的审查结果，不存在时返回 None

    Raises:
        PermissionError: 操作人无权限
    """
    if human_status not in ("已确认", "误报", "需修改", "已修改"):
        return None

    current = store.get("review_results", result_id)
    if not current:
        return None

    # ── 角色权限校验 ──
    _check_role_permission(reviewer_id, current, "review_result")

    old_status = current.get("human_status")
    old_note = current.get("note")

    updates: dict = {"human_status": human_status}
    if note:
        updates["note"] = note
    item = store.update("review_results", result_id, updates)
    if not item:
        return None

    # ── 审计埋点 ──
    audit_service.log_event(
        event_type=AuditEventType.REVIEW_RESULT_UPDATED,
        entity_type="review_result",
        entity_id=result_id,
        actor_id=reviewer_id,
        contract_id=current.get("contract_id"),
        old_value={"human_status": old_status, "note": old_note},
        new_value={"human_status": human_status, "note": note},
    )

    return ReviewResultResponse(**item)
```

- [ ] **Step 6: 服务层 — 重写 update_checklist_item（含角色校验 + 审计 + note 修复）**

用以下代码替换原有的 `update_checklist_item` 函数：

```python
def update_checklist_item(
    item_id: str,
    status: str,
    reviewer_id: str,
    note: Optional[str] = None,
) -> Optional[ChecklistItemResponse]:
    """更新审查清单项的复核状态（含角色权限校验和审计埋点）。

    Args:
        item_id: 清单项唯一标识
        status: 新的复核状态值
        reviewer_id: 复核人 ID
        note: 可选复核备注

    Returns:
        更新后的清单项，不存在时返回 None

    Raises:
        PermissionError: 操作人无权限
    """
    current = store.get("checklists", item_id)
    if not current:
        return None

    # ── 角色权限校验 ──
    _check_role_permission(reviewer_id, current, "checklist")

    old_status = current.get("status")
    old_note = current.get("note")

    updates: dict = {"status": status}
    if note:
        updates["note"] = note
    item = store.update("checklists", item_id, updates)
    if not item:
        return None

    # ── 审计埋点 ──
    audit_service.log_event(
        event_type=AuditEventType.CHECKLIST_UPDATED,
        entity_type="checklist",
        entity_id=item_id,
        actor_id=reviewer_id,
        contract_id=current.get("contract_id"),
        old_value={"status": old_status, "note": old_note},
        new_value={"status": status, "note": note},
    )

    return ChecklistItemResponse(**item)
```

- [ ] **Step 7: API 层 — 重写两个 PATCH 端点**

在 `api/review.py` 中，替换 `update_review_result` 端点（第 83-96 行）：

```python
@router.patch("/api/review-results/{result_id}", response_model=ReviewResultResponse)
def update_review_result(result_id: str, data: ReviewResultUpdate) -> ReviewResultResponse:
    """更新审查结果的人工复核状态（含角色权限校验）。

    操作人权限不足时返回 403，human_status 无效时返回 400。

    Args:
        result_id: 审查结果唯一标识
        data: 包含 human_status、reviewer_id 和可选 note 的请求体
    """
    if data.human_status not in ("已确认", "误报", "需修改", "已修改"):
        raise HTTPException(status_code=400, detail="无效的 human_status，应为：已确认/误报/需修改/已修改")

    try:
        result = review_service.update_review_result(
            result_id, data.human_status, data.reviewer_id, data.note,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    if not result:
        raise HTTPException(status_code=404, detail="审查结果不存在")
    return result
```

替换 `update_checklist_item` 端点（第 109-120 行）：

```python
@router.patch("/api/checklists/{item_id}", response_model=ChecklistItemResponse)
def update_checklist_item(item_id: str, data: ChecklistItemUpdate) -> ChecklistItemResponse:
    """更新审查清单项的复核状态（含角色权限校验）。

    操作人权限不足时返回 403。

    Args:
        item_id: 清单项唯一标识
        data: 包含 status、reviewer_id 和可选 note 的请求体
    """
    try:
        result = review_service.update_checklist_item(
            item_id, data.status.value, data.reviewer_id, data.note,
        )
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))

    if not result:
        raise HTTPException(status_code=404, detail="清单项不存在")
    return result
```

- [ ] **Step 8: 验证导入无错误**

Run: `cd backend && uv run python -c "from app.services import review_service; from app.api.review import router; print('OK')"`
Expected: `OK`

- [ ] **Step 9: Commit**

```bash
git add backend/app/services/review_service.py backend/app/api/review.py
git commit -m "feat: 角色权限校验 + 审计埋点 + PATCH 端点增强（403/400/404）"
```

---

### Task 9: 注册新路由到 main.py

**Files:**
- Modify: `backend/app/main.py`

- [ ] **Step 1: 在 main.py 中注册 audit 和 report 路由**

在 import 区域添加：
```python
from app.api.audit import router as audit_router
from app.api.report import router as report_router
```

在路由注册区域添加：
```python
app.include_router(audit_router)
app.include_router(report_router)
```

- [ ] **Step 2: 验证应用启动无错误**

Run: `cd backend && timeout 5 uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 2>&1 || true`
Expected: 启动日志无 import 错误

- [ ] **Step 3: Commit**

```bash
git add backend/app/main.py
git commit -m "feat: 注册 audit/report 路由到 FastAPI 应用"
```

---

### Task 10: 端到端验证

**Files:**
- No new/modified files

- [ ] **Step 1: 启动后端服务**

Run (background): `cd backend && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000`
Wait for startup.

- [ ] **Step 2: 验证审计日志查询 API**

Run: `curl -s http://127.0.0.1:8000/api/audit-logs | python -m json.tool`
Expected: 返回空列表 `[]`（因为没有审计事件发生）

- [ ] **Step 3: 验证报告 API — 创建 Markdown 报告**

Run:
```bash
curl -s -X POST http://127.0.0.1:8000/api/contracts/CT-0001/reports \
  -H "Content-Type: application/json" \
  -d '{"format": "md", "generated_by": "USER-001"}' | python -m json.tool
```
Expected: 返回 `{"status": "处理中", "id": "rpt-...", ...}`

- [ ] **Step 4: 轮询报告状态直到完成**

Run:
```bash
sleep 3
curl -s http://127.0.0.1:8000/api/reports/<RPT_ID> | python -m json.tool
```
Expected: `"status": "已完成"`, `"file_path"` 非空

- [ ] **Step 5: 下载 Markdown 报告**

Run: `curl -s http://127.0.0.1:8000/api/reports/<RPT_ID>/download | head -20`
Expected: Markdown 格式文本，以 `# 合同审查报告（简版）` 开头

- [ ] **Step 6: 验证报告后审计日志出现**

Run: `curl -s http://127.0.0.1:8000/api/audit-logs?contract_id=CT-0001 | python -m json.tool`
Expected: 包含 `"event_type": "report_generated"` 的条目

- [ ] **Step 7: 验证 Word 报告生成**

Run:
```bash
curl -s -X POST http://127.0.0.1:8000/api/contracts/CT-0001/reports \
  -H "Content-Type: application/json" \
  -d '{"format": "docx", "generated_by": "USER-004"}' | python -m json.tool
```
Expected: 返回处理中任务，等待后状态变为已完成

- [ ] **Step 8: 验证角色权限校验**

法务 (USER-001) 复核仅有 procurement 清单的结果应被拒绝：
```bash
# 先查一个清单项 ID
curl -s "http://127.0.0.1:8000/api/contracts/CT-0001/checklists" | python -m json.tool

# 用法务身份 PATCH procurement 清单项 → 应被拒绝
curl -s -X PATCH http://127.0.0.1:8000/api/checklists/<ITEM_ID> \
  -H "Content-Type: application/json" \
  -d '{"status": "已确认", "reviewer_id": "USER-001"}'
```
Expected: 403 Forbidden

- [ ] **Step 9: 停止服务，清理测试产生的 mock 数据（可选）**

Remove `backend/mock/audit_logs.json` and `backend/mock/report_tasks.json` if they were created during test.

- [ ] **Step 10: Commit 最终验证记录**

```bash
git add -A
git commit -m "test: Week 3 后端端到端验证通过"
```
