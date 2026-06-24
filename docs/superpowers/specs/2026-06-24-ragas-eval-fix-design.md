# Ragas 评估框架修复：ContextRecall nan 问题

## 问题

Ragas 评估中 `ContextRecall` 始终返回 `nan`。

## 根因

1. `InstructorModelArgs` 默认 `max_tokens=1024`，对 Ragas 结构化输出（LLM 输出 JSON 判定）来说太小
2. 长 `ground_truth` 文本导致 `IncompleteOutputException`，结构化输出截断
3. `_create_judge_llm()` 尝试通过 `llm_factory(model_args={"max_tokens": 4096})` 覆盖，但 `InstructorAdapter.create_llm()` 内部硬编码了 `model_args=InstructorModelArgs()`，导致参数冲突

## 修复

### 1. `_create_judge_llm()` — 直接构造 InstructorLLM

绕过 `llm_factory`，用 `InstructorLLM` + `InstructorModelArgs(max_tokens=4096)` 直接构造，获得精确控制。

### 2. 评测切换为 `ground_truth`

max_tokens 修复后，LLM 能处理完整 `ground_truth` 文本，不再需要退而用短 `reference`。

## 涉及文件

- `backend/tests/test_rag_evaluation.py` — 仅此一文件

## 不涉及

- `eval_data.json`、`rag/engine.py`、`pyproject.toml`、`uv.lock`

## 评估结果

**运行时间：** 2026-06-24
**提交：** `55f2415`
**环境：** KB 34 chunks / 7 docs | LLM Judge: deepseek-v4-flash | Reranker: qwen3-rerank

### Ragas 汇总

| 指标 | Chroma-Only | Upgraded | 改善 |
|---|---|---|---|
| context_precision | 0.5000 | **1.0000** | +0.5000 |
| context_recall | 0.5000 | 0.5000 | — |

### 简化 MRR/Hit@3

| 指标 | Chroma-Only | Upgraded |
|---|---|---|
| MRR | 0.569 | 0.708 |
| Hit@3 | 8/12 (66.7%) | 11/12 (91.7%) |

### 逐样本

| # | 条款类型 | 查询摘要 | Chroma | Upgraded |
|---|---|---|---|---|
| 1 | 价格与结算 | 第五条 付款方式：银行承兑汇票... | 3 条 | 3 条 |
| 2 | 交付与验收 | 第三条 质量要求：GB/T 14977-2008... | 3 条 | 3 条 |
| 3 | 质量与违约 | 第十条 违约责任：逾期交货... | 3 条 | 3 条 |
| 4 | 不可抗力 | 第十二条 不可抗力：地震、洪水... | 3 条 | 3 条 |
| 5 | 价格与结算 | 第七条 价格条款：我的钢铁网... | 3 条 | 3 条 |
| 6 | 争议解决 | 第九条 争议解决：协商不成... | 3 条 | 3 条 |
| 7 | 标的与数量 | 第二条 标的物：HRB400E螺纹钢... | 3 条 | 3 条 |
| 8 | 交付与验收 | 第八条 验收标准：3个工作日... | 3 条 | 3 条 |
| 9 | 发票与税务 | 第六条 发票开具：增值税专用发票... | 3 条 | 3 条 |
| 10 | 质量与违约 | 第十三条 合同解除：20%违约金... | 3 条 | 3 条 |
| 11 | 交付与验收 | 第四条 运输与交付：风险转移... | 3 条 | 3 条 |
| 12 | 保证金与担保 | 第十一条 履约保证金：合同总金额5%... | 3 条 | 3 条 |

### 分析

- **context_precision：** Upgraded 满分（1.0），BM25+RRF+Rerank 管线每次都能返回与查询相关的上下文，无噪声干扰
- **context_recall：** 两者持平（0.5），因为 KB 仅 34 chunks，大部分 ground_truth 详细内容（如法条引用、具体参数）在检索结果中查不到。随 KB 扩大，recall 会自然提升
- **MRR/Hit@3：** Upgraded 显著领先（+3 hits），BM25 稀疏检索有效补充了 Chroma 的语义盲区（如"银行承兑汇票"、"我的钢铁网"、"千分之一违约金"等关键词精确匹配）
