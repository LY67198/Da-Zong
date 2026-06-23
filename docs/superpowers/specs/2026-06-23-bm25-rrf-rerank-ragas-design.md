# BM25 + RRF 融合 + 重排序 + Ragas 评估 — 检索增强升级设计

**日期:** 2026-06-23
**状态:** 已批准

---

## 1. 背景与目标

当前 RAG 管线仅使用 Chroma 向量相似度检索，存在的问题：
- 向量检索对精确关键词匹配效果差（如 "甲方"、"第X条"）
- 无稀疏/稠密融合，单一检索存在召回盲区
- L2 距离相似度语义不直观（已修复转换为 0-1 分数）
- 无法定量衡量检索质量（无评估体系）

**目标：**
1. 新增 BM25 稀疏检索，与 Chroma 稠密检索形成互补
2. RRF 融合双路检索结果
3. DashScope 重排序精排融合后的候选集
4. Ragas 评估体系产出真实检索质量分数，并可对比升级前后效果

---

## 2. 范围拆解

本任务拆为两个阶段：

### 阶段 A：检索管线升级（BM25 + RRF + 重排序）
- 新增 `backend/app/rag/retrievers.py` — BM25 + Chroma 检索器封装
- 新增 `backend/app/rag/fusion.py` — RRF 融合逻辑
- 新增 `backend/app/rag/reranker.py` — DashScope TextReRank API 封装
- 修改 `backend/app/rag/engine.py` — 精简为协调器，`retrieve()` 改为管道调用

### 阶段 B：Ragas 评估体系
- 新增 `backend/tests/eval_data.json` — 手写 10-15 条评测样本
- 新增 `backend/tests/test_rag_evaluation.py` — Ragas 评测脚本
- `pyproject.toml` 新增 `ragas>=0.3.0` 为 dev 依赖
- 评估脚本支持升级前后管线对比输出

---

## 3. 检索负载

| 步骤 | 说明 | 数量 |
|---|---|---|
| BM25 召回 | LangChain BM25Retriever，稀疏检索 | top_k=10 |
| Chroma 召回 | 现有向量检索引擎，稠密检索 | top_k=10 |
| RRF 融合 | 双路结果 k=60 融合去重，输出候选集 | 最多 20 条 |
| DashScope 重排序 | TextReRank API 精排候选集 | 截断 top_n=3 |
| **最终输出** | 返回给 `_build_evidence()` | **3 条** |

`engine.retrieve()` 对外签名不变，`review_service.py` 零改动。

---

## 4. 文件结构

```
backend/app/rag/
  __init__.py       # 导出 rag_engine 单例（不变）
  engine.py         # 协调器：initialize() / index_document() / delete_document() / retrieve()
  retrievers.py     # BM25Retriever 封装 + ChromaRetriever 封装
  fusion.py         # RRF 融合（纯函数，无副作用）
  reranker.py       # DashScope TextReRank API 封装

backend/tests/
  eval_data.json            # 手写评测数据集
  test_rag_evaluation.py    # Ragas 评测脚本
```

### 4.1 engine.py — 协调器

现有 130+ 行拆为：
- 保留：`initialize()`, `index_document()`, `delete_document()`
- 精简：`retrieve()` 改为调用 `RetrievalPipeline`
- 新增：`_ensure_bm25_index()` — 从 Chroma 已有 chunks 构建 BM25 索引

调用签名不变：
```python
def retrieve(
    self, query: str, clause_type: str = "", top_k: int = 3
) -> list[dict]:
```

### 4.2 retrievers.py — 检索器

两个检索器封装为统一接口 `invoke(query, k) -> list[RetrievalHit]`：

```python
@dataclass
class RetrievalHit:
    chunk_id: str
    document_id: str
    source_type: str
    source_title: str
    chunk_text: str
    score: float  # BM25 分数 或 向量相似度(0-1)
```

- **ChromaRetriever**: 基于 `rag_engine._vector_store`，调用 `similarity_search_with_score`，分数转 0-1 后装入 `RetrievalHit`
- **BM25Retriever**: 使用 `langchain_community.retrievers.BM25Retriever`，从 Chroma 获取全量 chunks 建索引。`index_document()`/`delete_document()` 时增量更新

### 4.3 fusion.py — RRF 融合

纯函数，无外部依赖：
```python
def rrf_fusion(
    results_a: list[RetrievalHit],
    results_b: list[RetrievalHit],
    k: int = 60,
) -> list[RetrievalHit]:
```

按 `chunk_id` 去重，同一 chunk 在两边的 rank 分别计算 `1/(k+rank)` 后相加，降序排列。返回结果不截断（留给 reranker 处理）。

单边无结果时不报错，只用有结果的那边继续。

### 4.4 reranker.py — DashScope 重排序

```python
class DashScopeReranker:
    def rerank(
        self,
        query: str,
        candidates: list[RetrievalHit],
        top_n: int = 3,
    ) -> list[RetrievalHit]:
```

封装 DashScope TextReRank API（`dashscope.TextReRank.call`），用现有 `settings.qwen_api_key` 鉴权。

参数：
- `model`: `gte-rerank`（DashScope 重排序模型）
- `query`: 条款原文
- `documents`: 候选文档的 chunk_text 列表
- `top_n`: 3

异常处理：DashScope 调用失败时 warning 日志，回退到输入 candidates 直接截断 top_n。

---

## 5. 检索管线数据流

```
query (条款原文)
    │
    ├─→ BM25Retriever.invoke(query, k=10)   → 10 条 sparse hits
    │
    └─→ ChromaRetriever.invoke(query, k=10) → 10 条 dense hits
            │
            └─→ rrf_fusion(k=60)
                  → 融合排序，去重（第 3 步）
                    │
                    └─→ DashScopeReranker.rerank(top_n=3)
                          → 精排后取前 3 条（第 4 步）
                            │
                            └─→ retrieve() 返回 list[dict]
```

---

## 6. 对现有代码的影响

| 文件 | 改动 | 说明 |
|---|---|---|
| `rag/engine.py` | 重构 | 精简为协调器，`retrieve()` 改为管道调用 |
| `rag/retrievers.py` | 新增 | BM25 + Chroma 检索器封装 |
| `rag/fusion.py` | 新增 | RRF 融合纯函数 |
| `rag/reranker.py` | 新增 | DashScope 重排序封装 |
| `rag/__init__.py` | 不变 | 对外 `rag_engine` 单例不变 |
| `services/review_service.py` | **零改动** | `retrieve()` 签名不变 |
| `schemas/review.py` | **零改动** | EvidenceSource 不变 |
| `core/config.py` | 可能新增 | 如需 DashScope rerank model 配置，加一行 |
| `pyproject.toml` | 新增 dev 依赖 | `ragas>=0.3.0`（阶段 B） |

---

## 7. Ragas 评估体系（阶段 B）

### 7.1 评测数据

`backend/tests/eval_data.json`，10-15 条样本：

```json
[
  {
    "query": "第九条：双方因不可抗力导致无法履行合同的，可免除违约责任...",
    "reference": "根据《民法典》第590条，不可抗力是指不能预见、不能避免且不能克服的客观情况。",
    "clause_type": "不可抗力"
  }
]
```

query 来自合同条款，reference 来自 3 份知识文档中对应的合规依据。clause_type 用于分类统计各条款类型的检索效果。

### 7.2 评测指标

| 指标 | 含义 | 期望 |
|---|---|---|
| Context Precision | 检索结果中相关比例 | ↑ 越高越好 |
| Context Recall | 相关文档被检出的比例 | ↑ 越高越好 |
| Context Relevancy | 结果与 query 语义相关性 | ↑ 越高越好 |
| MRR | 第一条相关结果的排名倒数 | ↑ 越接近 1 越好 |

### 7.3 评测脚本

`backend/tests/test_rag_evaluation.py`：
- 读取 `eval_data.json`
- 遍历评测样本，调用两条管线（升级前 Chroma-only / 升级后 BM25+RRF+Rerank）
- 用 Ragas `evaluate()` 跑分
- 打印对比报告表格
- 非 CI 阻塞（手动运行 `pytest tests/test_rag_evaluation.py`）

---

## 8. 边界情况与容错

| 场景 | 处理 |
|---|---|
| BM25 首次使用无索引 | `initialize()` 时从 Chroma 全量构建 |
| Chroma 无向量数据 | 只用 BM25 单路结果，不报错 |
| RRF 一边召回为 0 | 融合继续，只算有结果的那边 |
| DashScope rerank 调用失败 | warning 日志，回退 RRF 融合结果截断 top_k |
| 索引后新增文档未入 BM25 | `index_document()` 增量更新 BM25 |
| 删除文档未从 BM25 清除 | `delete_document()` 增量更新 BM25 |
| 评测时 RAG 未就绪 | 测试跳过，输出提示而非失败 |

---

## 9. 新增依赖

```toml
# 阶段 A — BM25（langchain-community 已有，无需新增）
# 阶段 A — DashScope rerank（dashscope 已有，无需新增）
# 阶段 B — Ragas
[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.24.0",
    "httpx>=0.28.0",
    "ragas>=0.3.0",           # 新增
]
```

---

## 10. 验收标准

- [ ] `rag_engine.retrieve()` 返回 3 条证据不变，`review_service.py` 零改动
- [ ] 审查结果 SSE 中的 `compliance_basis` 使用新管线，前端无需改动
- [ ] BM25 + Chroma + RRF + rerank 任一环节失败不影响审查（优雅降级）
- [ ] 单边召回为空时管线正常工作
- [ ] `pytest tests/test_rag_evaluation.py` 跑通，输出升级前后对比分数
- [ ] 升级后检索质量（MRR / Precision / Recall）优于升级前单 Chroma 检索
