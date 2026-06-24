"""风险审查引擎 — SSE 流式任务执行器 + LLM + RAG 增强审查。

Week 1 MVP: 关键词模式匹配，无需 LLM 调用。
Week 2: DeepSeek Chat + RAG 证据注入审查 + 关键词规则兜底。
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Optional

from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from app.core.config import settings
from app.mock.data import store
from app.rag.engine import rag_engine
from app.services.sse_service import sse_manager
from app.services.audit_service import audit_service
from app.schemas.audit import AuditEventType
from app.schemas.review import (
    ReviewTaskResponse, ReviewTaskStatus, ReviewResultResponse,
    RiskLevel, EvidenceSource, RoleChecklistRef,
)
from app.schemas.checklist import ChecklistItemResponse, Role, ChecklistStatus


# =====================================================================
# 模块级 LLM 单例（避免每条条款重复创建 init_chat_model）
# =====================================================================

_llm_model = None
_model_lock = asyncio.Lock()


async def _get_llm():
    """获取或初始化 DeepSeek Chat 模型实例（单例，只创建一次）。"""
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
# LLM 审查 Prompt（Week 2: DeepSeek Chat + RAG 证据注入）
# =====================================================================

REVIEW_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深大宗商品交易合同审查专家。请审查以下合同条款，识别风险点。

审查要求：
1. 参考提供的知识库证据进行判断
2. 输出严格符合格式的 JSON
3. 不要输出 JSON 以外的任何内容

JSON 格式：
{{
    "risk_level": "高|中|低|无明显风险",
    "risk_type": "风险类型名称",
    "issue_summary": "问题说明",
    "suggestion": "修改建议",
    "suggested_text": "建议改写文本"
}}

风险等级定义：
- 高：可能导致重大损失、违法违规、合同目的无法实现
- 中：可能导致履约争议、付款争议或责任不清
- 低：表述不够严谨但短期影响有限
- 无明显风险：未发现明显问题

如果未发现风险，risk_level 填"无明显风险"，risk_type 留空，issue_summary 填"未发现明显风险点"。
"""),
    ("user", """合同条款类型：{clause_type}

条款原文：
{clause_text}

相关知识库证据：
{evidence_text}

请审查该条款并输出 JSON："""),
])


async def _llm_review(clause_text: str, clause_type: str, evidence: list[dict]) -> list[dict]:
    """使用 DeepSeek Chat + RAG 证据进行条款风险审查（异步）。

    失败时逐级回退：超时 → 重试 → 回退到关键词规则。

    Args:
        clause_text: 条款原文
        clause_type: 条款类型
        evidence: RAG 检索返回的知识片段列表

    Returns:
        风险列表（单元素），格式与 _match_risks 兼容
    """
    evidence_text = "\n".join([
        f"[{e.get('source_type', '')}] {e.get('source_title', '')}: {e.get('chunk_text', '')}"
        for e in evidence
    ]) if evidence else "未检索到直接相关知识依据，请基于合同审查一般原则进行判断。"

    # 获取 LLM 单例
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
            # 清理可能的 markdown 代码块包裹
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


async def _retrieve_evidence(clause_text: str, clause_type: str, top_k: int = 3) -> list[dict]:
    """从 RAG 知识库检索条款相关的证据片段（异步，线程池执行避免阻塞事件循环）。

    Args:
        clause_text: 条款原文（作为检索查询）
        clause_type: 条款类型
        top_k: 返回数量上限

    Returns:
        知识片段字典列表，RAG 未就绪时返回空列表
    """
    if not rag_engine.is_ready:
        return []
    return await asyncio.to_thread(
        rag_engine.retrieve, query=clause_text, clause_type=clause_type, top_k=top_k
    )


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


async def _check_role_permission(reviewer_id: str, entity: dict, entity_type: str) -> None:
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

    user = await store.get("users", reviewer_id)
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


def _build_evidence(rag_results: list[dict]) -> list[EvidenceSource]:
    """从 RAG 检索结果构建 EvidenceSource 列表。

    Args:
        rag_results: _retrieve_evidence 返回的知识片段列表

    Returns:
        EvidenceSource 列表，无结果时返回空列表
    """
    if rag_results:
        return [
            EvidenceSource(
                source_type=r.get("source_type", ""),
                source_title=r.get("source_title", ""),
                evidence_summary=r.get("chunk_text", "")[:200],
                similarity=r.get("similarity", 0.0),
                chunk_id=r.get("chunk_id"),
            )
            for r in rag_results
        ]
    return []


def _classify_risk_role(risk_type: str) -> str:
    """根据风险类型关键词判断归属角色，每条风险只分配给一个角色。

    匹配优先级: 财务 → 采购 → 法务（默认兜底）。
    """
    # 财务：付款/价格/发票/税务/担保/保证金/结算/汇率/定价/资金
    for kw in ["付款", "预付", "金额", "价格", "发票", "担保", "保证金", "结算",
               "汇率", "税务", "计价", "定价", "资金", "款项", "计费"]:
        if kw in risk_type:
            return "finance"
    # 采购：交付/验收/质量/数量/规格/标准/检验/标的/交货/计量/履约
    for kw in ["交付", "验收", "质量", "数量", "规格", "标准", "检验", "标的",
               "交货", "计量", "溢短装", "浮动权", "包装", "样品", "品质", "履约",
               "重量", "磅差"]:
        if kw in risk_type:
            return "procurement"
    # 法务：法律/合规/效力/格式/免责/管辖/仲裁/主体/资质/争议/违约责任/不可抗力等
    return "legal"


def _classify_clause_role(clause_type: str) -> str:
    """根据条款类型判断归属角色。"""
    if clause_type in ("主体与资质", "争议解决", "不可抗力"):
        return "legal"
    if clause_type in ("标的与数量", "交付与验收", "质量与违约"):
        return "procurement"
    if clause_type in ("价格与结算", "发票与税务", "担保与保证金"):
        return "finance"
    return "legal"  # "其他"类型默认法务


def _build_role_checklist(clause_type: str, risks: list[dict]) -> RoleChecklistRef:
    """根据条款类型和已识别风险，构建单角色审查清单。

    设计原则：每条审查结果只归属于一个角色，由首条中/高风险决定。
    若无中/高风险，则由条款类型决定。所有清单项归入同一角色，不交叉。

    Args:
        clause_type: 条款类型
        risks: 该条款命中的所有风险列表

    Returns:
        仅一个角色有内容的 RoleChecklistRef
    """
    ref = RoleChecklistRef()

    # ── 确定主角色：首条中/高风险 → 条款类型（兜底）──
    primary_role = _classify_clause_role(clause_type)
    for r in risks:
        if r["risk_level"] in (RiskLevel.HIGH, RiskLevel.MEDIUM):
            primary_role = _classify_risk_role(r["risk_type"])
            break

    # ── 条款类型项（仅主角色）──
    if clause_type in ("主体与资质", "争议解决", "不可抗力") and primary_role == "legal":
        ref.legal.append(f"核查{clause_type}相关条款的合法性和完整性")
    elif clause_type in ("标的与数量", "交付与验收", "质量与违约") and primary_role == "procurement":
        ref.procurement.append(f"确认{clause_type}条款的可执行性")
    elif clause_type in ("价格与结算", "发票与税务", "担保与保证金") and primary_role == "finance":
        ref.finance.append(f"审核{clause_type}条款的财务合规性")

    # ── 风险项（全部归入主角色）──
    for r in risks:
        if r["risk_level"] not in (RiskLevel.HIGH, RiskLevel.MEDIUM):
            continue
        if primary_role == "finance":
            ref.finance.append(f"确认'{r['risk_type']}'的审批和担保要求")
        elif primary_role == "procurement":
            ref.procurement.append(f"关注'{r['issue_summary']}'对履约的影响")
        else:
            ref.legal.append(f"评估'{r['risk_type']}'的法律风险和应对方案")

    return ref


# =====================================================================
# 审查任务管理
# =====================================================================

async def find_active_tasks(contract_id: str) -> list[ReviewTaskResponse]:
    """查找合同活跃的审查任务（待处理或审查中）。

    用于前端重连时复用现有任务，避免重复创建。

    Args:
        contract_id: 合同唯一标识

    Returns:
        活跃任务列表（通常最多一个）
    """
    tasks = await store.find("review_tasks", "contract_id", contract_id)
    active = [
        ReviewTaskResponse(**t) for t in tasks
        if t.get("status") in (ReviewTaskStatus.PENDING, ReviewTaskStatus.RUNNING)
    ]
    return active


async def recover_orphaned_tasks() -> int:
    """恢复服务器重启后遗留的孤儿任务。

    将所有状态为"审查中"或"待处理"的任务标记为"失败"，
    因为后台 asyncio.create_task 在重启后已丢失。

    Returns:
        恢复的任务数量
    """
    count = 0
    all_tasks = await store.all("review_tasks")
    for t in all_tasks:
        if t.get("status") in (ReviewTaskStatus.PENDING, ReviewTaskStatus.RUNNING):
            await store.update("review_tasks", t["id"], {"status": ReviewTaskStatus.FAILED})
            contract_id = t.get("contract_id")
            if contract_id:
                await store.update("contracts", contract_id, {"status": "审查失败"})
            count += 1
    return count


async def create_review_task(contract_id: str) -> Optional[ReviewTaskResponse]:
    """创建审查任务。

    前置条件：合同存在且至少有一条已拆分条款。
    如果已有活跃任务（待处理/审查中），返回 None 阻止重复创建。

    Args:
        contract_id: 合同唯一标识

    Returns:
        审查任务对象，合同不存在/无条款/已有活跃任务时返回 None
    """
    contract = await store.get("contracts", contract_id)
    if not contract:
        return None
    clauses = await store.find("clauses", "contract_id", contract_id)
    if not clauses:
        return None

    # ── 检查是否已有活跃任务，防止重复创建 ──
    existing = await find_active_tasks(contract_id)
    if existing:
        return None

    # ── 清理旧审查数据 ──
    old_results = await store.find("review_results", "contract_id", contract_id)
    for r in old_results:
        await store.delete("review_results", r["id"])
    old_checklists = await store.find("checklists", "contract_id", contract_id)
    for c in old_checklists:
        await store.delete("checklists", c["id"])

    task = await store.insert("review_tasks", {
        "contract_id": contract_id,
        "status": ReviewTaskStatus.PENDING,
        "total_clauses": len(clauses),
        "completed_clauses": 0,
        "high_risk_count": 0,
        "medium_risk_count": 0,
        "low_risk_count": 0,
    })
    # 更新合同状态为"审查中"
    await store.update("contracts", contract_id, {"status": "审查中"})

    # ── 审计埋点 ──
    await audit_service.log_event(
        event_type=AuditEventType.TASK_CREATED,
        entity_type="review_task",
        entity_id=task["id"],
        actor_id="system",
        contract_id=contract_id,
        new_value={"total_clauses": len(clauses)},
    )

    return ReviewTaskResponse(**task)


async def get_review_task(task_id: str) -> Optional[ReviewTaskResponse]:
    """按 ID 查询审查任务。

    Args:
        task_id: 审查任务唯一标识

    Returns:
        审查任务对象，不存在时返回 None
    """
    task = await store.get("review_tasks", task_id)
    return ReviewTaskResponse(**task) if task else None


async def get_review_results(contract_id: str) -> list[ReviewResultResponse]:
    """查询合同的所有审查结果。

    Args:
        contract_id: 合同唯一标识

    Returns:
        审查结果列表
    """
    items = await store.find("review_results", "contract_id", contract_id)
    return [ReviewResultResponse(**item) for item in items]


async def _auto_confirm_checklist_items(review_result: dict, user_role: str) -> None:
    """复核确认后自动将操作用户角色对应的清单项置为"已确认"。

    根据 review_result 中的 role_checklist 找到匹配的 checklist 项，
    将其状态从待确认 → 已确认，避免用户重复操作。

    Args:
        review_result: 审查结果数据
        user_role: 操作人的英文角色键（legal/procurement/finance/admin）
    """
    role_checklist: dict = review_result.get("role_checklist", {})
    contract_id: str = review_result.get("contract_id", "")

    # 确定需要确认的角色列表
    roles_to_confirm: list[str] = []
    if user_role == "admin":
        roles_to_confirm = ["legal", "procurement", "finance"]
    elif user_role in ("legal", "procurement", "finance"):
        roles_to_confirm = [user_role]

    for role_key in roles_to_confirm:
        target_items: list[str] = role_checklist.get(role_key, [])
        if not target_items:
            continue

        # 查找匹配的清单项：contract_id + role + item 文本
        all_checklists = await store.find("checklists", "contract_id", contract_id)
        for c in all_checklists:
            if c.get("role") != role_key:
                continue
            if c.get("item") in target_items and c.get("status") == "待确认":
                await store.update("checklists", c["id"], {"status": "已确认"})


async def update_review_result(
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

    current = await store.get("review_results", result_id)
    if not current:
        return None

    # ── 角色权限校验 ──
    await _check_role_permission(reviewer_id, current, "review_result")

    old_status = current.get("human_status")
    old_note = current.get("note")

    updates: dict = {"human_status": human_status}
    if note:
        updates["note"] = note
    item = await store.update("review_results", result_id, updates)
    if not item:
        return None

    # ── 审计埋点 ──
    await audit_service.log_event(
        event_type=AuditEventType.REVIEW_RESULT_UPDATED,
        entity_type="review_result",
        entity_id=result_id,
        actor_id=reviewer_id,
        contract_id=current.get("contract_id"),
        old_value={"human_status": old_status, "note": old_note},
        new_value={"human_status": human_status, "note": note},
    )

    # ── 复核"已确认"时自动联动清单项 ──
    if human_status == "已确认":
        user = await store.get("users", reviewer_id)
        if user:
            user_role: str = user.get("role", "")
            await _auto_confirm_checklist_items(current, user_role)

    return ReviewResultResponse(**item)


# =====================================================================
# SSE 后台审查任务执行器 (Week 1 Mock)
# =====================================================================

async def run_review_task(task_id: str) -> None:
    """后台并发审查任务 — 多条条款同时 RAG 检索 + LLM 审查，通过 SSE 推送事件。

    并发控制：使用 Semaphore(5) 限制同时进行的 LLM 调用数，避免 API 限流。
    执行流程:
    1. 获取任务和关联条款列表
    2. 发送 task_started SSE 事件
    3. 并发处理所有条款（Semaphore 控制最多 5 条同时进行）:
       a. 发送 clause_started 事件
       b. RAG 检索相关知识片段
       c. LLM (DeepSeek) 异步调用 ainvoke 进行风险审查
       d. JSON 解析失败时重试一次，仍失败则回退到关键词规则
       e. 取最高严重度风险作为结论
       f. 持久化审查结果，加锁更新进度统计
       g. 发送 clause_completed 事件
    4. 生成角色审查清单
    5. 更新任务和合同状态为"已完成"
    6. 发送 task_completed 事件

    Args:
        task_id: 审查任务唯一标识
    """
    task = await store.get("review_tasks", task_id)
    if not task:
        return

    contract_id: str = task["contract_id"]
    try:
        clauses = sorted(
            await store.find("clauses", "contract_id", contract_id),
            key=lambda x: x["clause_no"],
        )

        # 更新任务状态 → 审查中
        await store.update("review_tasks", task_id, {"status": ReviewTaskStatus.RUNNING})
        await sse_manager.publish(task_id, "task_started", {
            "task_id": task_id,
            "contract_id": contract_id,
            "total_clauses": len(clauses),
        })

        # ── 并发控制 ──
        semaphore = asyncio.Semaphore(5)  # 最多同时 5 条 LLM 调用
        counter_lock = asyncio.Lock()      # 保护计数器和任务进度更新
        counts = {"high": 0, "medium": 0, "low": 0, "completed": 0}

        async def _process_clause(clause: dict) -> None:
            """并发处理单条条款：RAG + LLM + 持久化 + SSE 推送。"""
            async with semaphore:
                # 通知前端：开始审查当前条款
                await sse_manager.publish(task_id, "clause_started", {
                    "clause_id": clause["id"],
                    "clause_no": clause["clause_no"],
                    "clause_type": clause["clause_type"],
                })

                # ── RAG 检索（独立异常处理，失败不影响后续审查）──
                try:
                    rag_results = await _retrieve_evidence(
                        clause["original_text"], clause["clause_type"],
                    )
                except Exception as exc:
                    logging.getLogger("review").warning(
                        f"条款 {clause.get('clause_no', '?')} RAG 检索失败: {exc}"
                    )
                    rag_results = []

                # ── LLM 风险审查（独立异常处理，失败回退关键词规则）──
                try:
                    risks = await _llm_review(
                        clause["original_text"], clause["clause_type"],
                        evidence=rag_results,
                    )
                except Exception as exc:
                    logging.getLogger("review").warning(
                        f"条款 {clause.get('clause_no', '?')} LLM 审查异常，回退默认判定: {exc}"
                    )
                    risks = [_classify_default_risk(clause["clause_type"])]

                if not risks:
                    risks = [_classify_default_risk(clause["clause_type"])]

                # 取最优先生效的风险项（按 HIGH > MEDIUM > LOW > NONE 排序）
                risk_order = {RiskLevel.HIGH: 0, RiskLevel.MEDIUM: 1, RiskLevel.LOW: 2, RiskLevel.NONE: 3}
                risks.sort(key=lambda r: risk_order.get(r["risk_level"], 99))
                primary = risks[0]

                # ── 生成证据和清单（无明显风险时不附带 RAG 来源）──
                evidence = [] if primary["risk_level"] == RiskLevel.NONE else _build_evidence(rag_results)
                role_checklist = _build_role_checklist(clause["clause_type"], risks)

                # ── 持久化审查结果 ──
                result = await store.insert("review_results", {
                    "task_id": task_id,
                    "contract_id": contract_id,
                    "clause_id": clause["id"],
                    "clause_type": clause["clause_type"],
                    "risk_level": primary["risk_level"],
                    "risk_type": primary["risk_type"],
                    "issue_summary": primary["issue_summary"],
                    "compliance_basis": [e.model_dump(mode="json") for e in evidence],
                    "suggestion": primary["suggestion"],
                    "suggested_text": primary["suggested_text"],
                    "role_checklist": role_checklist.model_dump(mode="json"),
                    "need_human_review": primary["risk_level"] in (RiskLevel.HIGH, RiskLevel.MEDIUM),
                    "human_status": None,
                })

                # ── 加锁更新计数器和任务进度 ──
                async with counter_lock:
                    if primary["risk_level"] == RiskLevel.HIGH:
                        counts["high"] += 1
                    elif primary["risk_level"] == RiskLevel.MEDIUM:
                        counts["medium"] += 1
                    elif primary["risk_level"] == RiskLevel.LOW:
                        counts["low"] += 1
                    counts["completed"] += 1

                    await store.update("review_tasks", task_id, {
                        "completed_clauses": counts["completed"],
                        "high_risk_count": counts["high"],
                        "medium_risk_count": counts["medium"],
                        "low_risk_count": counts["low"],
                    })

                    await sse_manager.publish(task_id, "progress_update", {
                        "completed": counts["completed"],
                        "total": len(clauses),
                        "high": counts["high"],
                        "medium": counts["medium"],
                        "low": counts["low"],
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
                    "suggested_text": primary["suggested_text"],
                    "compliance_basis": [e.model_dump(mode="json") for e in evidence],
                    "role_checklist": role_checklist.model_dump(mode="json"),
                })

        # 并发执行所有条款
        await asyncio.gather(*[_process_clause(c) for c in clauses])

        # ── 刷写持久化数据 ──
        await store.flush("review_results")
        await store.flush("review_tasks")

        # ── 生成多角色审查清单 ──
        await _generate_checklists(contract_id)

        # ── 审计埋点：审查完成 ──
        await audit_service.log_event(
            event_type=AuditEventType.TASK_COMPLETED,
            entity_type="review_task",
            entity_id=task_id,
            actor_id="system",
            contract_id=contract_id,
            new_value={"high_risk_count": counts["high"], "medium_risk_count": counts["medium"], "low_risk_count": counts["low"]},
        )

        # ── 更新最终状态 ──
        await store.update("review_tasks", task_id, {"status": ReviewTaskStatus.COMPLETED})
        await store.update("contracts", contract_id, {"status": "审查完成"})

        # 通知前端：审查任务完成
        await sse_manager.publish(task_id, "task_completed", {
            "task_id": task_id,
            "contract_id": contract_id,
            "high_risk_count": counts["high"],
            "medium_risk_count": counts["medium"],
            "low_risk_count": counts["low"],
        })
    except Exception as e:
        await store.update("review_tasks", task_id, {"status": ReviewTaskStatus.FAILED})
        await store.update("contracts", contract_id, {"status": "审查失败"})
        await audit_service.log_event(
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


# =====================================================================
# 审查清单生成 & 查询
# =====================================================================

async def _generate_checklists(contract_id: str) -> None:
    """从审查结果汇总生成多角色审查清单。

    遍历所有审查结果，将其中的 role_checklist 展开为独立的清单项记录，
    每条清单项关联原文条款 ID 和风险等级。

    Args:
        contract_id: 合同唯一标识
    """
    results = await store.find("review_results", "contract_id", contract_id)

    # 清除旧清单（每次审查重新生成）
    old_items = await store.find("checklists", "contract_id", contract_id)
    for c in old_items:
        await store.delete("checklists", c["id"])

    for result in results:
        role_ref: dict = result.get("role_checklist", {})
        for role_key in ("legal", "procurement", "finance"):
            items: list[str] = role_ref.get(role_key, [])
            for item_text in items:
                await store.insert("checklists", {
                    "contract_id": contract_id,
                    "role": role_key,
                    "item": item_text,
                    "related_clause_id": result.get("clause_id"),
                    "risk_level": result.get("risk_level"),
                    "action_required": "需复核并确认" if result.get("risk_level") in ("高", "中") else "可确认",
                    "status": ChecklistStatus.PENDING,
                })


async def get_checklists(contract_id: str) -> dict[str, list[ChecklistItemResponse]]:
    """查询合同的多角色审查清单，按 legal/procurement/finance 分组。

    Args:
        contract_id: 合同唯一标识

    Returns:
        {"legal": [...], "procurement": [...], "finance": [...]}
    """
    items = await store.find("checklists", "contract_id", contract_id)
    result: dict[str, list[ChecklistItemResponse]] = {"legal": [], "procurement": [], "finance": []}
    for item in items:
        role = item.get("role", "")
        if role in result:
            result[role].append(ChecklistItemResponse(**item))
    return result


async def update_checklist_item(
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
    current = await store.get("checklists", item_id)
    if not current:
        return None

    # ── 角色权限校验 ──
    await _check_role_permission(reviewer_id, current, "checklist")

    old_status = current.get("status")
    old_note = current.get("note")

    updates: dict = {"status": status}
    if note:
        updates["note"] = note
    item = await store.update("checklists", item_id, updates)
    if not item:
        return None

    # ── 审计埋点 ──
    await audit_service.log_event(
        event_type=AuditEventType.CHECKLIST_UPDATED,
        entity_type="checklist",
        entity_id=item_id,
        actor_id=reviewer_id,
        contract_id=current.get("contract_id"),
        old_value={"status": old_status, "note": old_note},
        new_value={"status": status, "note": note},
    )

    return ChecklistItemResponse(**item)
