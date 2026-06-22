"""报告导出服务 — 异步生成 Markdown 和 Word 审查报告。

POST 创建报告任务后立即返回（status=处理中），
后台 asyncio.task 异步生成报告文件，完成后更新任务状态。
"""

from datetime import datetime
from pathlib import Path
from typing import Optional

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

    async def create_report_task(self, contract_id: str, format: ReportFormat, generated_by: str) -> ReportTaskResponse:
        """创建报告生成任务，立即返回任务状态（处理中）。

        Args:
            contract_id: 合同 ID
            format: 报告格式
            generated_by: 操作人 ID

        Returns:
            新创建的报告任务
        """
        task = await store.insert(self.TABLE, {
            "contract_id": contract_id,
            "format": format.value,
            "status": ReportStatus.PROCESSING.value,
            "file_path": None,
            "error_message": None,
            "generated_by": generated_by,
        })
        return ReportTaskResponse(**task)

    async def get_report_task(self, task_id: str) -> Optional[ReportTaskResponse]:
        """查询报告任务状态。

        Args:
            task_id: 报告任务 ID

        Returns:
            报告任务，不存在时返回 None
        """
        task = await store.get(self.TABLE, task_id)
        return ReportTaskResponse(**task) if task else None

    async def get_contract_reports(self, contract_id: str) -> list[ReportTaskResponse]:
        """查询合同的所有报告任务。

        Args:
            contract_id: 合同 ID

        Returns:
            报告任务列表
        """
        items = await store.find(self.TABLE, "contract_id", contract_id)
        return [ReportTaskResponse(**item) for item in items]

    async def get_all_reports(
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
        all_tasks = await store.all(self.TABLE)
        contracts = await store.all("contracts")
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

    # ── 异步生成入口 ──

    async def generate_report(self, task_id: str) -> None:
        """后台异步生成报告并更新任务状态。

        生成成功：更新 status=已完成, file_path
        生成失败：更新 status=失败, error_message

        Args:
            task_id: 报告任务 ID
        """
        task = await store.get(self.TABLE, task_id)
        if not task:
            return

        contract_id = task["contract_id"]
        format = ReportFormat(task["format"])

        try:
            REPORTS_DIR.mkdir(parents=True, exist_ok=True)

            if format == ReportFormat.MARKDOWN:
                file_path = REPORTS_DIR / f"{task_id}.md"
                await self._generate_markdown(contract_id, file_path)
            else:
                file_path = REPORTS_DIR / f"{task_id}.docx"
                await self._generate_docx(contract_id, file_path)

            await store.update(self.TABLE, task_id, {
                "status": ReportStatus.COMPLETED.value,
                "file_path": str(file_path),
            })

            # ── 审计埋点 ──
            await audit_service.log_event(
                event_type=AuditEventType.REPORT_GENERATED,
                entity_type="report",
                entity_id=task_id,
                actor_id=task["generated_by"],
                contract_id=contract_id,
                note=f"格式: {task['format']}",
            )

        except Exception as e:
            await store.update(self.TABLE, task_id, {
                "status": ReportStatus.FAILED.value,
                "error_message": str(e),
            })

    # ── Markdown 报告生成 ──

    async def _generate_markdown(self, contract_id: str, file_path: Path) -> None:
        """生成 Markdown 简洁版报告（~2 页）。

        包含：合同概况、风险统计、高风险条款、角色清单摘要、证据来源。

        Args:
            contract_id: 合同 ID
            file_path: 输出文件路径
        """
        contract = await store.get("contracts", contract_id)
        if not contract:
            file_path.write_text("# 合同审查报告\n\n合同不存在。", encoding="utf-8")
            return
        clauses = await store.find("clauses", "contract_id", contract_id)
        results = await store.find("review_results", "contract_id", contract_id)
        checklists = await store.find("checklists", "contract_id", contract_id)

        high = sum(1 for r in results if r.get("risk_level") == "高")
        medium = sum(1 for r in results if r.get("risk_level") == "中")
        low = sum(1 for r in results if r.get("risk_level") == "低")
        none_count = sum(1 for r in results if r.get("risk_level") == "无明显风险")

        legal_count = sum(1 for c in checklists if c.get("role") == "legal" and c.get("status") == "待确认")
        procurement_count = sum(1 for c in checklists if c.get("role") == "procurement" and c.get("status") == "待确认")
        finance_count = sum(1 for c in checklists if c.get("role") == "finance" and c.get("status") == "待确认")

        titles_seen: set[str] = set()
        for r in results:
            for e in r.get("compliance_basis", []):
                titles_seen.add(e.get("source_title", ""))

        lines = [
            "# 合同审查报告（简版）",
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
            "| 指标 | 数量 |",
            "|---|---|",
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

    async def _generate_docx(self, contract_id: str, file_path: Path) -> None:
        """生成 Word 完整版报告（含封面、目录、完整明细）。

        结构：封面 → 合同概况 → 风险统计 → 逐条审查明细 →
              角色审查清单 → 人工复核记录 → 证据来源清单。

        Args:
            contract_id: 合同 ID
            file_path: 输出文件路径
        """
        from docx import Document
        from docx.shared import Pt
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.enum.table import WD_TABLE_ALIGNMENT

        contract = await store.get("contracts", contract_id)
        if not contract:
            return
        results = await store.find("review_results", "contract_id", contract_id)
        clauses = await store.find("clauses", "contract_id", contract_id)
        checklists = await store.find("checklists", "contract_id", contract_id)
        audit_logs = await store.find("audit_logs", "contract_id", contract_id)

        doc = Document()

        style = doc.styles["Normal"]
        font = style.font
        font.name = "SimSun"
        font.size = Pt(11)

        # ── 1. 封面 ──
        for _ in range(6):
            doc.add_paragraph("")
        title = doc.add_paragraph()
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title_run = title.add_run("合同审查报告")
        title_run.font.size = Pt(26)
        title_run.bold = True

        subtitle = doc.add_paragraph()
        subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
        subtitle_run = subtitle.add_run(contract.get("title", ""))
        subtitle_run.font.size = Pt(16)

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
                ("条款原文", clause.get("original_text") or ""),
                ("风险等级", r.get("risk_level") or ""),
                ("风险类型", r.get("risk_type") or ""),
                ("问题说明", r.get("issue_summary") or ""),
                ("修改建议", r.get("suggestion") or ""),
                ("建议改写文本", r.get("suggested_text") or ""),
                ("人工复核状态", r.get("human_status") or "未复核"),
            ]
            for i, (label, value) in enumerate(detail_fields):
                detail_table.cell(i, 0).text = label
                detail_table.cell(i, 1).text = value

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
        kd_docs = await store.all("knowledge_documents")
        if kd_docs:
            for kd in kd_docs:
                doc.add_paragraph(f"- [{kd.get('source_type', '')}] {kd.get('title', '')}")
        else:
            doc.add_paragraph("无已索引的知识文档。")

        doc.save(str(file_path))


# 全局报告服务单例
report_service = ReportService()
