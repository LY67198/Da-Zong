"""风险审查引擎 — Week 1 基于规则的风险匹配 + SSE 流式任务执行器。

Week 1 MVP: 关键词模式匹配，无需 LLM 调用。
Week 2 将替换为 LLM + RAG 审查，保留 SSE 任务框架。
"""

import asyncio
import random
from datetime import datetime
from typing import Optional

from app.mock.data import store
from app.services.sse_service import sse_manager
from app.schemas.review import (
    ReviewTaskResponse, ReviewTaskStatus, ReviewResultResponse,
    RiskLevel, EvidenceSource, RoleChecklistRef,
)
from app.schemas.checklist import ChecklistItemResponse, Role, ChecklistStatus


# =====================================================================
# 风险模式规则库
# =====================================================================

# 预定义的风险匹配模式列表 — Week 1 使用关键词命中匹配
# 每个模式包含: 触发关键词、风险等级、风险类型、问题说明、修改建议
RISK_PATTERNS: list[dict] = [
    {
        "keywords": ["概不负责", "概不承担", "不承担任何责任"],
        "risk_level": RiskLevel.HIGH,
        "risk_type": "单方免责条款",
        "issue_summary": "条款包含完全免除一方责任的表述，可能被认定为格式条款无效，或导致风险分配严重失衡。",
        "suggestion": "删除绝对免责表述，明确各方责任范围和限额，设定合理的免责条件和例外情形。",
    },
    {
        "keywords": ["最终解释权", "解释权归"],
        "risk_level": RiskLevel.HIGH,
        "risk_type": "格式条款无效风险",
        "issue_summary": "'最终解释权'条款在司法实践中通常被认定为无效格式条款，不利于争议解决中的公平解释。",
        "suggestion": "删除'最终解释权'表述，改为'双方协商一致后以书面形式明确'或约定具体解释规则。",
    },
    {
        "keywords": ["无条件付款", "无条件支付", "无论何种原因"],
        "risk_level": RiskLevel.HIGH,
        "risk_type": "付款条件失衡",
        "issue_summary": "无条件付款条款可能导致买方在卖方未履约或履约不合格时仍需付款，丧失抗辩权。",
        "suggestion": "将付款与交货、验收、发票等履约节点绑定，明确付款前置条件。",
    },
    {
        "keywords": ["预付款", "预付"],
        "risk_level": RiskLevel.MEDIUM,
        "risk_type": "预付款风险",
        "issue_summary": "预付款比例较高或未绑定履约担保条件，买方承担卖方违约时的资金损失风险。",
        "suggestion": "设置预付款上限比例，绑定履约担保或保函，明确退款条件和违约责任。",
    },
    {
        "keywords": ["违约金", "赔偿"],
        "risk_level": RiskLevel.MEDIUM,
        "risk_type": "违约金条款",
        "issue_summary": "违约金约定需要审查是否过高或过低，以及计算基准是否明确。",
        "suggestion": "明确违约金计算基数、比例和上限，确保与可能损失相适应。",
    },
    {
        "keywords": ["不可抗力", "免责"],
        "risk_level": RiskLevel.LOW,
        "risk_type": "不可抗力范围",
        "issue_summary": "不可抗力条款需要明确具体范围和通知义务，避免范围过于宽泛或模糊。",
        "suggestion": "列举典型不可抗力事件，明确通知时限、证明材料和后续处理方式。",
    },
    {
        "keywords": ["仲裁", "诉讼", "管辖"],
        "risk_level": RiskLevel.LOW,
        "risk_type": "争议解决条款",
        "issue_summary": "争议解决方式和管辖法院的约定需明确唯一，避免约定不明导致管辖权争议。",
        "suggestion": "明确选择仲裁或诉讼，指定具体仲裁机构或有管辖权的法院。",
    },
]


# =====================================================================
# 风险匹配 & 辅助函数
# =====================================================================

def _match_risks(clause_text: str, clause_type: str) -> list[dict]:
    """将条款文本与风险模式规则库进行关键词匹配。

    每个模式只需命中任一关键词即触发，同一模式在一条条款中只触发一次。

    Args:
        clause_text: 条款原文
        clause_type: 条款类型（当前版本仅用于日志，不参与匹配逻辑）

    Returns:
        命中的风险列表，每个元素包含 risk_level/risk_type/issue_summary/suggestion/suggested_text
    """
    matched: list[dict] = []
    for pattern in RISK_PATTERNS:
        for kw in pattern["keywords"]:
            if kw in clause_text:
                matched.append({
                    "risk_level": pattern["risk_level"],
                    "risk_type": pattern["risk_type"],
                    "issue_summary": pattern["issue_summary"],
                    "suggestion": pattern["suggestion"],
                    "suggested_text": "",
                })
                break  # 同一模式只命中一次
    return matched


def _classify_default_risk(clause_type: str) -> dict:
    """当无关键词命中时的默认风险判定。

    根据条款类型给出保守的风险评估：
    - 价格与结算、质量与违约 → 中风险（核心交易条件）
    - 争议解决 → 低风险（需确认管辖权）
    - 其他类型 → 无明显风险

    Args:
        clause_type: 条款类型

    Returns:
        包含 risk_level/risk_type/issue_summary/suggestion/suggested_text 的字典
    """
    if clause_type in ("价格与结算", "质量与违约"):
        level = RiskLevel.MEDIUM
        summary = "该条款涉及核心交易条件，建议重点审查。"
    elif clause_type in ("争议解决",):
        level = RiskLevel.LOW
        summary = "该条款为常规法律条款，建议确认管辖权明确。"
    else:
        level = RiskLevel.NONE
        summary = "未发现明显风险点。"
    return {
        "risk_level": level,
        "risk_type": "",
        "issue_summary": summary,
        "suggestion": "",
        "suggested_text": "",
    }


def _generate_mock_evidence(clause_type: str, risk_type: str) -> list[EvidenceSource]:
    """生成模拟的 RAG 证据来源（Week 1 mock）。

    Week 2 将替换为真实的 Chroma 向量检索结果。

    Args:
        clause_type: 条款类型
        risk_type: 风险类型

    Returns:
        证据来源列表（无风险时为空白）
    """
    if not risk_type:
        return []
    return [
        EvidenceSource(
            source_type="企业合同知识库",
            source_title="大宗商品采购合同审查指引",
            evidence_summary=f"关于'{risk_type}'的审查要点：相关条款应遵循公平原则和商业惯例。",
            similarity=round(random.uniform(0.72, 0.95), 2),
        )
    ]


def _build_role_checklist(clause_type: str, risks: list[dict]) -> RoleChecklistRef:
    """根据条款类型和已识别风险，构建法务/采购/财务三侧审查清单。

    生成规则:
    - 法务: 关注主体资质、争议解决、不可抗力类条款 + 中高风险项
    - 采购: 关注标的、交付、质量类条款 + 中高风险项对履约的影响
    - 财务: 关注价格结算、发票税务、担保类条款 + 付款/预付相关风险

    Args:
        clause_type: 条款类型
        risks: 该条款命中的所有风险列表

    Returns:
        包含 legal/procurement/finance 三个字符串列表的 RoleChecklistRef
    """
    ref = RoleChecklistRef()

    # ── 法务清单项 ──
    if clause_type in ("主体与资质", "争议解决", "不可抗力"):
        ref.legal.append(f"核查{clause_type}相关条款的合法性和完整性")
    for r in risks:
        if r["risk_level"] in (RiskLevel.HIGH, RiskLevel.MEDIUM):
            ref.legal.append(f"评估'{r['risk_type']}'的法律风险和应对方案")

    # ── 采购清单项 ──
    if clause_type in ("标的与数量", "交付与验收", "质量与违约"):
        ref.procurement.append(f"确认{clause_type}条款的可执行性")
    for r in risks:
        if r["risk_level"] in (RiskLevel.HIGH, RiskLevel.MEDIUM):
            ref.procurement.append(f"关注'{r['issue_summary']}'对履约的影响")

    # ── 财务清单项 ──
    if clause_type in ("价格与结算", "发票与税务", "担保与保证金"):
        ref.finance.append(f"审核{clause_type}条款的财务合规性")
    for r in risks:
        if "付款" in r["risk_type"] or "预付" in r["risk_type"]:
            ref.finance.append(f"确认'{r['risk_type']}'的审批和担保要求")

    return ref


# =====================================================================
# 审查任务管理
# =====================================================================

def create_review_task(contract_id: str) -> Optional[ReviewTaskResponse]:
    """创建审查任务。

    前置条件：合同存在且至少有一条已拆分条款。

    Args:
        contract_id: 合同唯一标识

    Returns:
        审查任务对象，合同不存在或无条款时返回 None
    """
    contract = store.get("contracts", contract_id)
    if not contract:
        return None
    clauses = store.find("clauses", "contract_id", contract_id)
    if not clauses:
        return None

    task = store.insert("review_tasks", {
        "contract_id": contract_id,
        "status": ReviewTaskStatus.PENDING,
        "total_clauses": len(clauses),
        "completed_clauses": 0,
        "high_risk_count": 0,
        "medium_risk_count": 0,
        "low_risk_count": 0,
    })
    # 更新合同状态为"审查中"
    store.update("contracts", contract_id, {"status": "审查中"})
    return ReviewTaskResponse(**task)


def get_review_task(task_id: str) -> Optional[ReviewTaskResponse]:
    """按 ID 查询审查任务。

    Args:
        task_id: 审查任务唯一标识

    Returns:
        审查任务对象，不存在时返回 None
    """
    task = store.get("review_tasks", task_id)
    return ReviewTaskResponse(**task) if task else None


def get_review_results(contract_id: str) -> list[ReviewResultResponse]:
    """查询合同的所有审查结果。

    Args:
        contract_id: 合同唯一标识

    Returns:
        审查结果列表
    """
    items = store.find("review_results", "contract_id", contract_id)
    return [ReviewResultResponse(**item) for item in items]


def update_review_result(
    result_id: str,
    human_status: str,
    note: Optional[str] = None,
) -> Optional[ReviewResultResponse]:
    """更新审查结果的人工复核状态和备注。

    Args:
        result_id: 审查结果唯一标识
        human_status: 人工复核标记（已确认/误报/需修改/已修改）
        note: 可选复核备注

    Returns:
        更新后的审查结果，不存在时返回 None
    """
    updates: dict = {"human_status": human_status}
    if note:
        updates["note"] = note
    item = store.update("review_results", result_id, updates)
    return ReviewResultResponse(**item) if item else None


# =====================================================================
# SSE 后台审查任务执行器 (Week 1 Mock)
# =====================================================================

async def run_review_task(task_id: str) -> None:
    """后台异步审查任务 — 逐条审查条款并通过 SSE 推送事件。

    执行流程:
    1. 获取任务和关联条款列表
    2. 发送 task_started SSE 事件
    3. 逐条条款:
       a. 发送 clause_started 事件
       b. 模拟 0.3s 处理延迟
       c. 执行关键词风险匹配（无命中时使用默认判定）
       d. 取最高严重度风险作为结论
       e. 生成 mock 证据和角色清单
       f. 持久化审查结果，更新进度统计
       g. 发送 clause_completed 事件
    4. 生成角色审查清单
    5. 更新任务和合同状态为"已完成"
    6. 发送 task_completed 事件

    Args:
        task_id: 审查任务唯一标识
    """
    task = store.get("review_tasks", task_id)
    if not task:
        return

    contract_id: str = task["contract_id"]
    clauses = sorted(
        store.find("clauses", "contract_id", contract_id),
        key=lambda x: x["clause_no"],
    )

    # 更新任务状态 → 审查中
    store.update("review_tasks", task_id, {"status": ReviewTaskStatus.RUNNING})
    await sse_manager.publish(task_id, "task_started", {
        "task_id": task_id,
        "contract_id": contract_id,
        "total_clauses": len(clauses),
    })

    high, medium, low = 0, 0, 0

    for clause in clauses:
        # 通知前端：开始审查当前条款
        await sse_manager.publish(task_id, "clause_started", {
            "clause_id": clause["id"],
            "clause_no": clause["clause_no"],
            "clause_type": clause["clause_type"],
        })

        # 模拟 LLM 审查耗时（Week 2 将替换为真实 API 调用）
        await asyncio.sleep(0.3)

        # ── 风险匹配 ──
        risks = _match_risks(clause["original_text"], clause["clause_type"])
        if not risks:
            risks = [_classify_default_risk(clause["clause_type"])]

        # 取最优先生效的风险项（按 HIGH > MEDIUM > LOW > NONE 排序）
        risk_order = {RiskLevel.HIGH: 0, RiskLevel.MEDIUM: 1, RiskLevel.LOW: 2, RiskLevel.NONE: 3}
        risks.sort(key=lambda r: risk_order.get(r["risk_level"], 99))
        primary = risks[0]

        # ── 生成证据和清单 ──
        evidence = _generate_mock_evidence(clause["clause_type"], primary["risk_type"])
        role_checklist = _build_role_checklist(clause["clause_type"], risks)

        # ── 持久化审查结果 ──
        result = store.insert("review_results", {
            "task_id": task_id,
            "contract_id": contract_id,
            "clause_id": clause["id"],
            "clause_type": clause["clause_type"],
            "risk_level": primary["risk_level"],
            "risk_type": primary["risk_type"],
            "issue_summary": primary["issue_summary"],
            "compliance_basis": [e.model_dump() for e in evidence],
            "suggestion": primary["suggestion"],
            "suggested_text": primary["suggested_text"],
            "role_checklist": role_checklist.model_dump(),
            "need_human_review": primary["risk_level"] in (RiskLevel.HIGH, RiskLevel.MEDIUM),
            "human_status": None,
        })

        # ── 更新风险计数 ──
        if primary["risk_level"] == RiskLevel.HIGH:
            high += 1
        elif primary["risk_level"] == RiskLevel.MEDIUM:
            medium += 1
        elif primary["risk_level"] == RiskLevel.LOW:
            low += 1

        # 更新任务统计进度
        completed = store.count("review_results")
        store.update("review_tasks", task_id, {
            "completed_clauses": completed,
            "high_risk_count": high,
            "medium_risk_count": medium,
            "low_risk_count": low,
        })

        # 通知前端：当前条款审查完成
        await sse_manager.publish(task_id, "clause_completed", {
            "clause_id": clause["id"],
            "clause_no": clause["clause_no"],
            "review_result_id": result["id"],
            "risk_level": primary["risk_level"],
            "risk_type": primary["risk_type"],
            "issue_summary": primary["issue_summary"],
            "suggestion": primary["suggestion"],
        })

    # ── 生成多角色审查清单 ──
    _generate_checklists(contract_id)

    # ── 更新最终状态 ──
    store.update("review_tasks", task_id, {"status": ReviewTaskStatus.COMPLETED})
    store.update("contracts", contract_id, {"status": "审查完成"})

    # 通知前端：审查任务完成
    await sse_manager.publish(task_id, "task_completed", {
        "task_id": task_id,
        "contract_id": contract_id,
        "high_risk_count": high,
        "medium_risk_count": medium,
        "low_risk_count": low,
    })


# =====================================================================
# 审查清单生成 & 查询
# =====================================================================

def _generate_checklists(contract_id: str) -> None:
    """从审查结果汇总生成多角色审查清单。

    遍历所有审查结果，将其中的 role_checklist 展开为独立的清单项记录，
    每条清单项关联原文条款 ID 和风险等级。

    Args:
        contract_id: 合同唯一标识
    """
    results = store.find("review_results", "contract_id", contract_id)

    # 清除旧清单（每次审查重新生成）
    old_items = store.find("checklists", "contract_id", contract_id)
    for c in old_items:
        store.delete("checklists", c["id"])

    for result in results:
        role_ref: dict = result.get("role_checklist", {})
        for role_key in ("legal", "procurement", "finance"):
            items: list[str] = role_ref.get(role_key, [])
            for item_text in items:
                store.insert("checklists", {
                    "contract_id": contract_id,
                    "role": role_key,
                    "item": item_text,
                    "related_clause_id": result.get("clause_id"),
                    "risk_level": result.get("risk_level"),
                    "action_required": "需复核并确认" if result.get("risk_level") in ("高", "中") else "可确认",
                    "status": ChecklistStatus.PENDING,
                })


def get_checklists(contract_id: str) -> dict[str, list[ChecklistItemResponse]]:
    """查询合同的多角色审查清单，按 legal/procurement/finance 分组。

    Args:
        contract_id: 合同唯一标识

    Returns:
        {"legal": [...], "procurement": [...], "finance": [...]}
    """
    items = store.find("checklists", "contract_id", contract_id)
    result: dict[str, list[ChecklistItemResponse]] = {"legal": [], "procurement": [], "finance": []}
    for item in items:
        role = item.get("role", "")
        if role in result:
            result[role].append(ChecklistItemResponse(**item))
    return result


def update_checklist_item(item_id: str, status: str) -> Optional[ChecklistItemResponse]:
    """更新审查清单项的复核状态。

    Args:
        item_id: 清单项唯一标识
        status: 新的复核状态值

    Returns:
        更新后的清单项，不存在时返回 None
    """
    item = store.update("checklists", item_id, {"status": status})
    return ChecklistItemResponse(**item) if item else None
