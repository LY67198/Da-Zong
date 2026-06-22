"""合同服务层 — 合同 CRUD 和条款拆分引擎。

Week 1 MVP: 基于正则表达式的段落级拆分 + 关键词匹配条款分类。
Week 2 将引入 LangChain TextSplitter 替代正则拆分。
"""

import re
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.mock.data import store
from app.schemas.contract import (
    ContractCreate, ContractResponse, ContractListItem,
    ContractStatus, ContractTextInput,
)
from app.schemas.clause import ClauseResponse, ClauseType


# =====================================================================
# 合同 CRUD
# =====================================================================

async def create_contract(data: ContractCreate) -> ContractResponse:
    """创建新合同，状态初始为"待解析"。

    Args:
        data: 合同创建请求体

    Returns:
        创建后的完整合同对象
    """
    item = await store.insert("contracts", {
        **data.model_dump(mode="json"),
        "status": ContractStatus.PENDING_PARSE,
        "raw_text": None,
    })
    return ContractResponse(**item)


async def get_contract(contract_id: str) -> Optional[ContractResponse]:
    """按 ID 获取合同详情。

    Args:
        contract_id: 合同唯一标识

    Returns:
        合同对象，不存在时返回 None
    """
    item = await store.get("contracts", contract_id)
    return ContractResponse(**item) if item else None


async def delete_contract(contract_id: str) -> bool:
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
    contract = await store.get("contracts", contract_id)
    if not contract:
        return False

    # 先收集报告文件路径（在删除记录前，否则 find 查不到）
    report_tasks = await store.find("report_tasks", "contract_id", contract_id)
    report_file_paths = [rt["file_path"] for rt in report_tasks if rt.get("file_path")]

    # 级联删除各表的关联记录（含 report_tasks 记录本身）
    for table in ["clauses", "review_tasks", "review_results", "checklists", "report_tasks"]:
        related = await store.find(table, "contract_id", contract_id)
        for item in related:
            await store.delete(table, item["id"])

    # 删除对应的报告文件
    for fp in report_file_paths:
        Path(fp).unlink(missing_ok=True)

    # 删除合同本身
    return await store.delete("contracts", contract_id)


async def list_contracts() -> list[ContractListItem]:
    """获取合同列表，按创建时间倒序排列。

    每条记录附带风险数量（review_results 数量）作为摘要信息。

    Returns:
        合同列表项数组
    """
    items = await store.all("contracts")
    results: list[ContractListItem] = []
    for item in items:
        clauses = await store.find("clauses", "contract_id", item["id"])
        review_results = await store.find("review_results", "contract_id", item["id"])
        results.append(ContractListItem(
            id=item["id"],
            title=item["title"],
            commodity_type=item["commodity_type"],
            contract_type=item["contract_type"],
            counterparty=item["counterparty"],
            status=item.get("status", ContractStatus.PENDING_PARSE),
            risk_count=len(review_results),
            created_at=item.get("created_at", ""),
        ))
    return sorted(results, key=lambda r: r.created_at, reverse=True)


async def update_contract(contract_id: str, data: dict) -> Optional[ContractResponse]:
    """按 ID 更新合同字段。

    Args:
        contract_id: 合同唯一标识
        data: 待更新的字段字典

    Returns:
        更新后的合同对象，不存在时返回 None
    """
    item = await store.update("contracts", contract_id, data)
    return ContractResponse(**item) if item else None


async def set_contract_text(contract_id: str, text: str) -> Optional[ContractResponse]:
    """设置合同原文并立即触发条款拆分流水线。

    执行流程：
    1. 保存 raw_text，状态置为"待解析"
    2. 调用 _split_clauses 进行正则分段 → 关键词分类 → 持久化
    3. 返回更新后的合同

    Args:
        contract_id: 合同唯一标识
        text: 合同全文

    Returns:
        更新后的合同对象，失败返回 None
    """
    await store.update("contracts", contract_id, {"raw_text": text, "status": ContractStatus.PENDING_PARSE})
    # 立即执行条款拆分
    await _split_clauses(contract_id, text)
    return await get_contract(contract_id)


# =====================================================================
# 条款拆分引擎
# =====================================================================

# 条款类型 → 中文关键词映射，用于自动分类
CLAUSE_TYPE_KEYWORDS: dict[ClauseType, list[str]] = {
    ClauseType.SUBJECT_QUALIFICATION: ["甲方", "乙方", "合同双方", "主体", "授权代表", "资质", "营业执照"],
    ClauseType.SUBJECT_QUANTITY: ["数量", "规格", "计量", "质量标准", "标的", "商品名称", "型号"],
    ClauseType.PRICE_SETTLEMENT: ["价格", "单价", "总价", "结算", "付款", "价款", "人民币", "元/吨", "调整"],
    ClauseType.DELIVERY_ACCEPTANCE: ["交货", "验收", "运输", "交付", "物流", "卸货", "签收"],
    ClauseType.QUALITY_BREACH: ["违约", "赔偿", "质量异议", "索赔", "罚则", "违约金", "解除"],
    ClauseType.INVOICE_TAX: ["发票", "税率", "增值税", "税务", "开票", "抵扣"],
    ClauseType.GUARANTEE_DEPOSIT: ["保证金", "担保", "质押", "抵押", "履约保函"],
    ClauseType.DISPUTE_RESOLUTION: ["争议", "仲裁", "诉讼", "管辖", "法院", "适用法律"],
    ClauseType.FORCE_MAJEURE: ["不可抗力", "免责", "自然灾害", "政府行为"],
}

# 中文条款编号正则 — 匹配"第X条"、①②③、数字序号、(一)(二)等常见条款分隔标记
SECTION_PATTERN = re.compile(
    r"(?:^|\n)\s*"
    r"(?:"
    r"(?:第[一二三四五六七八九十百千\d]+条|[①②③④⑤⑥⑦⑧⑨⑩\d]+[、.．])"
    r"|"
    r"(?:\d+[.、)．]\s*)"
    r"|"
    r"(?:[（(]\s*[一二三四五六七八九十\d]+\s*[)）])"
    r")",
    re.MULTILINE,
)


def _identify_clause_type(text: str) -> ClauseType:
    """基于关键词评分的条款类型识别。

    遍历 CLAUSE_TYPE_KEYWORDS，对条款文本进行简单命中计数，
    返回命中最多的条款类型；无命中时返回"其他"。

    Args:
        text: 条款文本

    Returns:
        匹配度最高的 ClauseType
    """
    scores: dict[ClauseType, int] = {}
    for ctype, keywords in CLAUSE_TYPE_KEYWORDS.items():
        scores[ctype] = sum(1 for kw in keywords if kw in text)
    if not scores:
        return ClauseType.OTHER
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else ClauseType.OTHER


def _split_by_sections(text: str) -> list[tuple[int, int, str]]:
    """第一步拆分：按条款编号正则将全文切分为 section。

    使用 SECTION_PATTERN 找到所有条款起始位置，
    相邻匹配之间为一个 section。

    Args:
        text: 合同全文

    Returns:
        [(起始字符位置, 结束字符位置, 段落文本), ...]
    """
    matches = list(SECTION_PATTERN.finditer(text))
    if not matches:
        # 无条款编号时整篇作为一个段落
        return [(0, len(text), text.strip())]

    sections: list[tuple[int, int, str]] = []
    for i, match in enumerate(matches):
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        section_text = text[start:end].strip()
        if section_text:
            sections.append((start, end, section_text))
    return sections


def _split_by_paragraphs(sections: list[tuple[int, int, str]]) -> list[tuple[int, int, str]]:
    """第二步拆分：对过长的 section 按自然段（双换行）进一步切分。

    跳过长度 < 200 字符或无法再拆的 section。

    Args:
        sections: _split_by_sections 的输出

    Returns:
        进一步拆分后的 [(起始位置, 结束位置, 段落文本), ...]
    """
    result: list[tuple[int, int, str]] = []
    for sec_start, sec_end, sec_text in sections:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", sec_text) if p.strip()]
        if len(paragraphs) <= 1 or len(sec_text) < 200:
            # 短段落或无法再拆：保持原样
            result.append((sec_start, sec_end, sec_text))
            continue
        # 在 section 内定位每个自然段的位置偏移
        offset = sec_start
        for para in paragraphs:
            idx = sec_text.find(para, offset - sec_start) if offset >= sec_start else 0
            para_start = sec_start + idx
            para_end = para_start + len(para)
            result.append((para_start, para_end, para))
            offset = para_end
    return result


async def _split_clauses(contract_id: str, text: str) -> list[ClauseResponse]:
    """条款拆分流水线主函数。

    执行三步流水线：
    1. _split_by_sections: 按条款编号切分
    2. _split_by_paragraphs: 按自然段进一步切分
    3. _identify_clause_type: 关键词评分分类
    完成后更新合同状态为"已解析"。

    Args:
        contract_id: 合同唯一标识
        text: 合同全文

    Returns:
        拆分并持久化后的条款列表
    """
    # 清除旧条款（支持重新解析）
    old_clauses = await store.find("clauses", "contract_id", contract_id)
    for c in old_clauses:
        await store.delete("clauses", c["id"])

    sections = _split_by_sections(text)
    chunks = _split_by_paragraphs(sections)

    results: list[ClauseResponse] = []
    for i, (start, end, chunk_text) in enumerate(chunks, start=1):
        ctype = _identify_clause_type(chunk_text)
        item = await store.insert("clauses", {
            "contract_id": contract_id,
            "clause_no": i,
            "clause_type": ctype.value,
            "original_text": chunk_text,
            "start_position": start,
            "end_position": end,
        })
        results.append(ClauseResponse(**item))

    # 更新合同状态为"已解析"
    await store.update("contracts", contract_id, {"status": ContractStatus.PARSED})
    return results


# =====================================================================
# 条款查询
# =====================================================================

async def get_clauses(contract_id: str) -> list[ClauseResponse]:
    """查询合同的所有条款，按条款序号排序。

    Args:
        contract_id: 合同唯一标识

    Returns:
        条款列表
    """
    items = await store.find("clauses", "contract_id", contract_id)
    return [ClauseResponse(**item) for item in sorted(items, key=lambda x: x["clause_no"])]


async def update_clause_type(clause_id: str, new_type: str) -> Optional[ClauseResponse]:
    """修改条款类型（人工纠正自动分类）。

    Args:
        clause_id: 条款唯一标识
        new_type: 新的条款类型值

    Returns:
        更新后的条款对象，不存在时返回 None
    """
    item = await store.update("clauses", clause_id, {"clause_type": new_type})
    return ClauseResponse(**item) if item else None
