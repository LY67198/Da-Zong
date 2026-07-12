# RAG 检索 & 知识库全链路拆解

> 按数据流向梳理每个环节的输入、做了什么、输出、谁消费输出。

---

## 一、文档入库线

### 1.1 `api/knowledge.py` — 路由入口

```
POST /api/knowledge/documents           → knowledge_service.create_document()
POST /api/knowledge/documents/{id}/upload → knowledge_service.set_document_text()
POST /api/knowledge/documents/{id}/index  → knowledge_service.index_document()
```

**角色：** 纯转发，不写逻辑。前端调哪个端点就转给 `knowledge_service` 的哪个函数。

---

### 1.2 `services/knowledge_service.py` — 业务编排

#### ① `create_document(data)`

- **输入：** `{title, source_type}` 等前端表单数据
- **做了：** `store.insert("knowledge_documents", payload)` 在 JSON 里插一条记录
- **输出：** `KnowledgeDocumentResponse`（id + title + source_type + indexed=false + has_file=false）
- **谁用：** 前端 `KnowledgePage`，列表里渲染这张"空壳卡"

#### ② `set_document_text(doc_id, text)`

- **输入：** doc_id + 从文件解析出来的纯文本（一整篇，可能几万字）
- **做了：** `store.update("knowledge_documents", doc_id, {"raw_text": text})` 把文本存进去
- **输出：** 更新后的文档对象（has_file=true）
- **谁用：** 前端卡片显示"已上传"状态

#### ③ `index_document(doc_id)`

- **输入：** doc_id
- **做了：**
  1. 从 store 取出 `raw_text`
  2. 调 `rag_engine.index_document(doc_id, title, source_type, chunks=[raw_text])`
  3. 把返回的 `chunk_count` 写回 store：`indexed=true, chunk_count=实数值`
- **输出：** `KnowledgeDocumentResponse`（indexed=true, chunk_count=3~10）
- **谁用：** 前端卡片显示绿色"已索引"徽标 + 分块数

---

### 1.3 `rag/engine.py:index_document()` — 切分 + 向量化 + 入库

核心入口：

```python
# engine.py:103-167
def index_document(doc_id, title, source_type, chunks):
```

**输入：** doc_id + 文档标题 + 来源类型 + `[一整篇原始文本]`

**做了什么：**

```
Step 1: RecursiveCharacterTextSplitter(chunk_size=500, overlap=50)
        把原始文本按优先级 \n\n → \n → 。→ ；→ ， 切开
        每块 ~500 字，相邻块重叠 50 字（防止关键信息被切断）
        结果：["民法典第497条 有下列情形之一的该格式条款无效...", ...]

Step 2: 去重。扫描 Chroma 里已有的 chunk_id，跳过已存在的块

Step 3: 每个块包一层 LangChain Document:
        Document(
          page_content = "民法典第497条...",
          metadata     = {chunk_id, document_id, source_type, source_title}
        )

Step 4: Chroma.add_documents(new_docs)
        → 千问 DashScope 自动把 page_content 转 768 维向量
        → 写入 backend/chroma/

Step 5: bm25_retriever.add_documents(new_docs)
        → 中文分词 → 加到 BM25Okapi 的 tokenized corpus
        → 重建 BM25 索引矩阵

Step 6: 返回 chunk_count（本次新增了多少块）
```

**输出：** `int` — 新增的分块数量（比如 5）

**谁用：** `knowledge_service.index_document()` 拿这个数字写回 store 给前端展示。

---

### 1.4 `rag/retrievers.py:BM25Retriever.add_documents()` — BM25 索引增量更新

```python
# retrievers.py:107-119
def add_documents(self, documents):
```

**输入：** 新加的几个 `LangChain Document` 对象

**做了什么：**

```
对每个新 doc:
  _tokenize(doc.page_content)
    → 正则 r"[\u4e00-\u9fff]|[^\u4e00-\u9fff\s]+"
    → "民法典第497条格式条款无效"
    → ["民","法","典","第","497","条","格","式","条","款","无","效"]
  加到 self._tokenized_corpus

全量重建 BM25Okapi(self._tokenized_corpus)
  → 内部计算每个 token 的 IDF 值 + 每个文档的 TF 向量
```

**输出：** 无返回值（修改内部状态 `self._bm25`）

**谁用：** 后续检索时 `BM25Retriever.invoke()` 用这个 `self._bm25` 算 BM25 分数。

---

## 二、审查检索线

### 2.1 `services/review_service.py:_retrieve_evidence()`

```python
# review_service.py:221-236
async def _retrieve_evidence(clause_text, clause_type, top_k=3):
```

**输入：** 一条条款的原文（如"第八条 付款方式：买方应在收到货物后30日内支付全款..."）+ 条款类型

**做了什么：**

```
if not rag_engine.is_ready:  # Qwen API Key 没配 / Chroma 挂了
    return []                # 不给证据，不阻塞审查

asyncio.to_thread(rag_engine.retrieve, query=clause_text, top_k=3)
  → 丢线程池执行，避免 Chroma 的同步 I/O 阻塞 FastAPI 事件循环
```

**输出：** `list[dict]`，每条是：

```python
{
    "chunk_id": "KD-0001-chunk-0-0",
    "document_id": "KD-0001",
    "source_type": "法规",
    "source_title": "民法典合同编核心审查条文",
    "chunk_text": "第四百九十七条 有下列情形之一的，该格式条款无效...",
    "similarity": 0.8723
}
```

最多 3 条，RAG 挂了返回 `[]`。

**谁用：** `_llm_review()` 拿这个拼进 Prompt 当证据。

---

### 2.2 `rag/engine.py:retrieve()` — 四步编排

```python
# engine.py:61-101
def retrieve(query, clause_type="", top_k=3):
```

**输入：** query=条款原文, top_k=3

**做了什么 — 四步管线：**

```
bm25_hits   = self._bm25_retriever.invoke(query, k=10)    # 关键词召回
chroma_hits = self._chroma_retriever.invoke(query, k=10)  # 语义召回

fused   = rrf_fusion(bm25_hits, chroma_hits, k=60)        # 双路融合

reranked = self._reranker.rerank(query, fused, top_n=3)   # 精排取 Top3

return [ {chunk_id, document_id, source_type, source_title, chunk_text, similarity}, ... ]
```

**输出：** `list[dict]`，跟上面 2.1 的格式一样，最多 3 条。

**谁用：** `_retrieve_evidence()` → `_llm_review()`

---

### 2.3 `rag/retrievers.py:BM25Retriever.invoke()` — BM25 检索

```python
# retrievers.py:140-175
def invoke(self, query, k=10):
```

**输入：** query=条款原文, k=10

**做了什么：**

```python
tokenized_query = _tokenize(query)   # 同样的中文分词
scores = self._bm25.get_scores(tokenized_query)
  # 对 corpus 里每个文档算 BM25 分数：
  #   score(doc, query) = Σ IDF(token) × TF(token, doc) × (k1+1) / (TF + k1×(1-b+b×doc_len/avg_len))
  # 简单理解：query 里的关键词在 doc 里出现次数越多、越稀有，分数越高

取 top 10 → 包成 RetrievalHit(chunk_id, document_id, ..., score=真实BM25分数)
```

**输出：** `list[RetrievalHit]`，10 条，每条带真实 BM25 分数（如 8.32, 5.17, ...）

**谁用：** `engine.retrieve()` 拿这 10 条送进 RRF 融合。

---

### 2.4 `rag/retrievers.py:ChromaRetriever.invoke()` — Chroma 向量检索

```python
# retrievers.py:45-72
def invoke(self, query, k=10):
```

**输入：** query=条款原文, k=10

**做了什么：**

```python
docs_with_scores = self._vector_store.similarity_search_with_score(query, k=10)
  # Chroma 内部：query → 千问 Embedding → 768维向量 → 和库里的向量算 L2 距离
  # 返回 (Document, L2_distance) 按距离升序

for doc, score in docs_with_scores:
    score = 1.0 / (1.0 + score)  # L2距离 → 0~1相似度
    # L2=0 → 1.0,  L2=2 → 0.33,  L2趋于∞ → 0
```

**输出：** `list[RetrievalHit]`，10 条，相似度 0~1（如 0.87, 0.72...）

**谁用：** 同上，送进 RRF 融合。

---

### 2.5 `rag/fusion.py:rrf_fusion()` — RRF 融合

```python
# fusion.py:20-61
def rrf_fusion(results_a, results_b, k=60):
```

**输入：** BM25 的 10 条 + Chroma 的 10 条（已各自按分数降序排好）

**做了什么：**

```python
对每条 hit，RRF 分数 = Σ 1/(60 + 它在各自列表里的排名)

例：某块 "KD-0001-chunk-0-0"
  在 BM25 列表排第 1 → 1/(60+1) = 0.01639
  在 Chroma 列表排第 3 → 1/(60+3) = 0.01587
  融合分数 = 0.01639 + 0.01587 = 0.03226

按 chunk_id 去重：
  两路都有 → 分数相加（boost 效应）
  只在一路 → 只取单路的分数（互补效应）

按融合分数降序排列
```

**输出：** `list[RetrievalHit]`，去重后 ~15 条，按 RRF 分数降序

**谁用：** `reranker.rerank()` 拿这 15 条做精排。

---

### 2.6 `rag/reranker.py:DashScopeReranker.rerank()` — DashScope 重排序

```python
# reranker.py:41-68
def rerank(self, query, candidates, top_n=3):
```

**输入：** query=条款原文, candidates=15条融合结果, top_n=3

**做了什么：**

```python
if len(candidates) <= top_n:
    return candidates  # 不够 3 条就不排了

documents = [hit.chunk_text for hit in candidates]  # 只取纯文本

resp = TextReRank.call(
    model="qwen3-rerank",
    query=query,           # 条款原文
    documents=documents,   # 15 段候选文本
    top_n=3,
)
# DashScope API 用 qwen3-rerank 模型做 cross-encoder：
#   把 query 和每个 document 拼一起，直接算语义相关性分数
#   比向量检索的 L2 距离准得多，但慢且贵

返回: [{index: 3, relevance_score: 0.91}, {index: 7, score: 0.83}, ...]
    → 把对应 index 的 hit 取出，score 更新为 relevance_score
    → 失败则降级：candidates[:3]（直接用融合前 3 条）
```

**输出：** `list[RetrievalHit]`，精排后的 top 3，score 现在是 0~1 的相关性分数

**谁用：** `engine.retrieve()` 转成 dict 返回给 `_retrieve_evidence()`

---

### 2.7 `services/review_service.py:_build_evidence()` + `_llm_review()`

#### `_build_evidence(rag_results)` — 转成 Pydantic 模型

**输入：** RAG 返回的 3 条 dict

**做了：** 每条包成 `EvidenceSource(source_type=..., source_title=..., evidence_summary=截取前200字, similarity=...)`

**输出：** `list[EvidenceSource]`（Pydantic 模型）

**谁用：** 两处——

1. **持久化**：`model_dump(mode="json")` 后写入 `review_results` 的 `compliance_basis` 字段
2. **SSE 推送**：通过 `clause_completed` 事件把 `compliance_basis` 实时推给前端

#### `_llm_review(clause_text, clause_type, evidence)` — LLM 审查

**输入：** 条款原文 + 条款类型 + RAG 的 3 条证据

**做了什么：**

```python
# Step 1: 拼 evidence_text
evidence_text = "\n".join([
    f"[{e.get('source_type')}] {e.get('source_title')}: {e.get('chunk_text')}"
    for e in evidence
])

# Step 2: 注入 Prompt
prompt = REVIEW_PROMPT.format(
    clause_text   = "第八条 付款方式...",
    clause_type   = "价格与结算",
    evidence_text = "[法规] 民法典...\n[行业指引] 国内贸易...\n[标准] T/GXDSL..."
)

# Step 3: 调 DeepSeek
llm.ainvoke(prompt) → 30s 超时 → JSON 解析
  → 失败则重试一次
  → 还失败则回退到关键词匹配 _match_risks()
```

**输出：** `[{"risk_level": "高", "risk_type": "付款条件失衡", "issue_summary": "...", "suggestion": "...", "suggested_text": "..."}]`

**谁用：** `run_review_task()` 里的 `_process_clause()` — 拿这个结果去持久化 + SSE 推送。

---

## 三、数据流向总图

```
knowledge_service.create_document()     → store JSON          → 前端 KnowledgePage
knowledge_service.set_document_text()   → store JSON          → 前端 KnowledgePage
knowledge_service.index_document()      → chunk_count         → 前端 KnowledgePage
       │
       └──→ rag_engine.index_document()
              │
              ├──→ TextSplitter ───→ 切好的文本块
              ├──→ Chroma.add_documents() ───→ 向量写入磁盘
              └──→ BM25Retriever.add_documents() ───→ BM25 索引矩阵
                                                          │
              ════════════════════════════════════════════╪═══════
                                                          │  入库线
              ════════════════════════════════════════════╪═══════
                                                          │  检索线
              _retrieve_evidence(clause_text)             │
                │                                         │
                └──→ rag_engine.retrieve(query)           │
                       │                                  │
                       ├─→ BM25Retriever.invoke() ───→ 10条 (BM25分数)
                       ├─→ ChromaRetriever.invoke() ──→ 10条 (余弦相似度)
                       │                                  │
                       ├─→ rrf_fusion() ──────────────→ ~15条 (RRF分数)
                       │                                  │
                       ├─→ reranker.rerank() ─────────→ 3条 (相关性分数)
                       │                                  │
                       └─→ list[dict]  ─────────────────┘
                              │
                _build_evidence(rag_results)
                  → EvidenceSource 列表
                  → 持久化到 review_results.compliance_basis  ← 前端审查面板用
                  → SSE clause_completed 推送给前端           ← 实时显示证据来源
                              │
                _llm_review(clause_text, clause_type, evidence)
                  → evidence 拼成 evidence_text 字符串
                  → 注入 REVIEW_PROMPT
                  → DeepSeek Chat → JSON
                  → {"risk_level", "risk_type", "issue_summary", ...}
                              │
                run_review_task() / _process_clause()
                  → 持久化 review_results               ← 前端 fetchResults 用
                  → SSE 推送到浏览器                     ← 前端实时更新
```

---

## 四、关键文件索引

| 环节 | 文件 |
|---|---|
| 知识库 API 入口 | `api/knowledge.py` |
| 知识库业务逻辑 | `services/knowledge_service.py` |
| 文档切分 + 向量化 + Chroma 写入 | `rag/engine.py:index_document()` |
| 中文分词 | `rag/retrievers.py:_tokenize()` |
| BM25 关键词检索 | `rag/retrievers.py:BM25Retriever` |
| Chroma 语义检索 + L2→相似度转换 | `rag/retrievers.py:ChromaRetriever` |
| RRF 双路融合 | `rag/fusion.py:rrf_fusion()` |
| DashScope 重排序 | `rag/reranker.py:DashScopeReranker` |
| 检索入口（四步编排） | `rag/engine.py:retrieve()` |
| 审查时调用 RAG | `services/review_service.py:_retrieve_evidence()` |
| 证据包成 Pydantic 模型 | `services/review_service.py:_build_evidence()` |
| 证据拼入 LLM Prompt + 调 DeepSeek | `services/review_service.py:_llm_review()` |

---

## 五、一句话总结

每条 RAG 证据的旅行路径：

```
原始文档(.txt) → TextSplitter切分 → 千问Embedding向量化 → Chroma落盘 + BM25索引
                                              ↓
审查时：条款原文 → BM25(关键词) + Chroma(语义) → RRF融合 → qwen3-rerank精排 → Top3
                                              ↓
                             拼入 LLM Prompt → DeepSeek 审查 → 风险结果JSON
                                              ↓
                             持久化到 JSON + SSE 实时推给前端展示
```
