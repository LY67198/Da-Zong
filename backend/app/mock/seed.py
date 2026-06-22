"""MVP 演示用种子数据填充模块。"""

from app.mock.data import store


async def seed_demo_data() -> None:
    """向空的 mock 表中插入演示数据（已有数据时跳过）。"""

    # ── 演示用户 ──
    await store.seed_if_empty("users", [
        {"id": "USER-001", "name": "李法务", "role": "legal"},
        {"id": "USER-002", "name": "张采购", "role": "procurement"},
        {"id": "USER-003", "name": "王财务", "role": "finance"},
        {"id": "USER-004", "name": "陈管理", "role": "admin"},
    ])

    # ── 示例合同（待解析状态） ──
    await store.seed_if_empty("contracts", [
        {
            "id": "CT-0001",
            "title": "山西焦煤集团煤炭采购合同",
            "commodity_type": "煤炭",
            "contract_type": "采购合同",
            "counterparty": "山西焦煤集团有限责任公司",
            "raw_text": None,
            "status": "待解析",
        },
    ])

    # ── 知识库文档（待索引状态） ──
    await store.seed_if_empty("knowledge_documents", [
        {
            "id": "KD-0001",
            "title": "大宗商品采购合同审查指引",
            "source_type": "企业合同知识库",
            "effective_date": "2025-01-01",
            "scope": "适用于煤炭、钢材、有色金属等大宗商品采购合同审查",
            "indexed": False,
            "chunk_count": 0,
        },
        {
            "id": "KD-0002",
            "title": "中华人民共和国民法典（合同编）相关条款",
            "source_type": "法规",
            "effective_date": "2021-01-01",
            "scope": "合同履行、违约责任、争议解决相关条款",
            "indexed": False,
            "chunk_count": 0,
        },
        {
            "id": "KD-0003",
            "title": "煤炭买卖合同纠纷典型案例汇编",
            "source_type": "行业案例",
            "effective_date": "2024-06-01",
            "scope": "煤炭行业合同纠纷常见风险点和判决要点",
            "indexed": False,
            "chunk_count": 0,
        },
    ])
