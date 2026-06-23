# 知识库管理 UX 重构 & Bug 修复 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix has_file bug causing duplicate uploads, and redesign knowledge base page with search, create modal, and detail modal.

**Architecture:** Backend: add `has_file` to response schema, `raw_text` to create schema, new content endpoint. Frontend: replace inline form + upload zone with search bar + create modal (CreateDocModal), add detail modal (DocDetailModal), make cards clickable. Remove DocUploadZone.vue.

**Tech Stack:** Python 3.13 + FastAPI (backend), Vue 3 + Pinia + Tailwind CSS (frontend)

---

## File Structure

| File | Action | Purpose |
|------|--------|---------|
| `backend/app/schemas/knowledge.py` | Modify | Add `has_file`, `raw_text` fields |
| `backend/app/services/knowledge_service.py` | Modify | Compute `has_file`, save `raw_text` on create |
| `backend/app/api/knowledge.py` | Modify | Add content endpoint |
| `frontend/src/utils/api.js` | Modify | Add `getKnowledgeContent` |
| `frontend/src/stores/knowledge.js` | Modify | Add `fetchContent`, fix upload flow |
| `frontend/src/views/KnowledgePage.vue` | Modify | Search bar + create button, remove form/upload |
| `frontend/src/components/CreateDocModal.vue` | Create | Create document modal |
| `frontend/src/components/DocDetailModal.vue` | Create | Document detail modal |
| `frontend/src/components/KnowledgeDocCard.vue` | Modify | Clickable card, remove upload entry |
| `frontend/src/components/DocUploadZone.vue` | Delete | Functionality merged into CreateDocModal |

---

### Task 1: Backend schema — add has_file and raw_text

**Files:**
- Modify: `backend/app/schemas/knowledge.py`

- [ ] **Step 1: Add `has_file` to `KnowledgeDocumentResponse` and `raw_text` to `KnowledgeDocumentCreate`**

```python
# backend/app/schemas/knowledge.py

from pydantic import BaseModel, Field
from enum import Enum
from typing import Optional


class KnowledgeSourceType(str, Enum):
    REGULATION = "法规"
    ENTERPRISE = "企业合同知识库"
    INDUSTRY_CASE = "行业案例"


class KnowledgeDocumentCreate(BaseModel):
    title: str = Field(..., description="文档标题")
    source_type: KnowledgeSourceType
    effective_date: Optional[str] = None
    scope: Optional[str] = None
    description: Optional[str] = None
    raw_text: Optional[str] = None  # 粘贴文本场景，创建时直接附带正文


class KnowledgeDocumentResponse(BaseModel):
    id: str
    title: str
    source_type: KnowledgeSourceType
    effective_date: Optional[str] = None
    scope: Optional[str] = None
    description: Optional[str] = None
    indexed: bool = False
    chunk_count: int = 0
    has_file: bool = False  # raw_text 非空则为 True
    created_at: str = ""


class KnowledgeChunk(BaseModel):
    chunk_id: str
    document_id: str
    source_type: str
    source_title: str
    chunk_text: str
    metadata: dict = Field(default_factory=dict)
```

- [ ] **Step 2: Commit**

```bash
cd D:\DA-ZONG-project && git add backend/app/schemas/knowledge.py && git commit -m "feat: add has_file to KnowledgeDocumentResponse, raw_text to KnowledgeDocumentCreate"
```

---

### Task 2: Backend service — compute has_file, save raw_text on create

**Files:**
- Modify: `backend/app/services/knowledge_service.py`

- [ ] **Step 1: Update service to compute `has_file` and handle `raw_text` on create**

```python
# backend/app/services/knowledge_service.py
"""Knowledge document management service - upload, store text, prepare for indexing."""
from typing import Optional

from app.mock.data import store
from app.schemas.knowledge import (
    KnowledgeDocumentCreate, KnowledgeDocumentResponse,
)


def _to_response(item: dict) -> KnowledgeDocumentResponse:
    """将存储 dict 转为响应模型，自动计算 has_file。"""
    item.setdefault("indexed", False)
    item.setdefault("chunk_count", 0)
    item.setdefault("has_file", bool(item.get("raw_text", "").strip()))
    return KnowledgeDocumentResponse(**item)


async def create_document(data: KnowledgeDocumentCreate) -> KnowledgeDocumentResponse:
    payload = data.model_dump(mode="json")
    # 去除 None 值，避免覆盖后端默认值
    payload = {k: v for k, v in payload.items() if v is not None}
    item = await store.insert("knowledge_documents", payload)
    return _to_response(item)


async def get_document(doc_id: str) -> Optional[KnowledgeDocumentResponse]:
    item = await store.get("knowledge_documents", doc_id)
    return _to_response(item) if item else None


async def list_documents() -> list[KnowledgeDocumentResponse]:
    items = await store.all("knowledge_documents")
    return [_to_response(item) for item in items]


async def set_document_text(doc_id: str, text: str) -> Optional[KnowledgeDocumentResponse]:
    await store.update("knowledge_documents", doc_id, {"raw_text": text})
    return await get_document(doc_id)


async def index_document(doc_id: str) -> Optional[KnowledgeDocumentResponse]:
    """使用 LangChain TextSplitter + Qwen Embedding + Chroma 完成向量化索引。"""
    from app.rag.engine import rag_engine

    doc = await store.get("knowledge_documents", doc_id)
    if not doc:
        return None
    raw = doc.get("raw_text", "")
    if not raw:
        return None

    chunk_count = rag_engine.index_document(
        doc_id=doc_id,
        title=doc.get("title", ""),
        source_type=doc.get("source_type", ""),
        chunks=[raw],
    )
    await store.update("knowledge_documents", doc_id, {
        "indexed": True,
        "chunk_count": chunk_count,
    })
    return await get_document(doc_id)
```

- [ ] **Step 2: Commit**

```bash
cd D:\DA-ZONG-project && git add backend/app/services/knowledge_service.py && git commit -m "fix: compute has_file from raw_text, support raw_text in create_document"
```

---

### Task 3: Backend API — add content endpoint

**Files:**
- Modify: `backend/app/api/knowledge.py`

- [ ] **Step 1: Add `GET /api/knowledge/documents/{doc_id}/content` endpoint**

```python
# backend/app/api/knowledge.py
# Add this new endpoint before the last line of the file

@router.get("/documents/{doc_id}/content")
async def get_knowledge_document_content(doc_id: str):
    """返回文档完整正文内容，用于前端详情展示和下载。"""
    from app.mock.data import store
    doc = await store.get("knowledge_documents", doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="知识文档不存在")
    raw_text = doc.get("raw_text", "")
    if not raw_text:
        raise HTTPException(status_code=404, detail="该文档暂无正文内容")
    return {
        "doc_id": doc_id,
        "title": doc.get("title", ""),
        "raw_text": raw_text,
    }
```

The import for `store` is already available via `knowledge_service` — but to keep it simple, import `store` directly. Place this endpoint above the existing `index_knowledge_document` route to keep the file organized.

- [ ] **Step 2: Commit**

```bash
cd D:\DA-ZONG-project && git add backend/app/api/knowledge.py && git commit -m "feat: add GET /api/knowledge/documents/{id}/content endpoint"
```

---

### Task 4: Frontend API & store — add content fetch

**Files:**
- Modify: `frontend/src/utils/api.js`
- Modify: `frontend/src/stores/knowledge.js`

- [ ] **Step 1: Add `getKnowledgeContent` to api.js**

In `api.js`, add below the `indexDocument` line (line 48):

```javascript
getKnowledgeContent: (docId) => request(`/knowledge/documents/${docId}/content`),
```

- [ ] **Step 2: Add `fetchContent` to store and fix upload flow**

```javascript
// frontend/src/stores/knowledge.js
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../utils/api'

export const useKnowledgeStore = defineStore('knowledge', () => {
  const docs = ref([])
  const loading = ref(false)

  async function fetchAll() {
    loading.value = true
    try { docs.value = await api.getKnowledgeDocs() }
    finally { loading.value = false }
  }

  async function create(data) {
    const doc = await api.createKnowledgeDoc(data)
    docs.value.unshift(doc)
    return doc
  }

  async function uploadFile(docId, file) {
    const updated = await api.uploadKnowledgeFile(docId, file)
    // 更新本地列表中的文档
    const idx = docs.value.findIndex(d => d.id === docId)
    if (idx !== -1) docs.value[idx] = updated
    return updated
  }

  async function indexDoc(docId) {
    const updated = await api.indexDocument(docId)
    const idx = docs.value.findIndex(d => d.id === docId)
    if (idx !== -1) docs.value[idx] = updated
    return updated
  }

  async function fetchContent(docId) {
    return await api.getKnowledgeContent(docId)
  }

  return { docs, loading, fetchAll, create, uploadFile, indexDoc, fetchContent }
})
```

- [ ] **Step 3: Commit**

```bash
cd D:\DA-ZONG-project && git add frontend/src/utils/api.js frontend/src/stores/knowledge.js && git commit -m "feat: add content fetch API, fix store to update local docs after upload/index"
```

---

### Task 5: KnowledgePage.vue — search bar + create button layout

**Files:**
- Modify: `frontend/src/views/KnowledgePage.vue`

- [ ] **Step 1: Rewrite KnowledgePage.vue**

```vue
<template>
  <div>
    <h2 class="text-[24px] font-semibold text-text-primary mb-6">知识库管理</h2>

    <!-- 搜索栏 + 创建按钮 -->
    <div class="flex items-center gap-3 mb-6">
      <div class="flex-1 relative">
        <input
          v-model="searchQuery"
          placeholder="搜索知识文档..."
          class="w-full px-4 py-2 pl-9 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-2 focus:ring-accent/40"
        />
      </div>
      <button
        @click="showCreateModal = true"
        class="px-4 py-2 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors whitespace-nowrap"
      >
        + 创建文档
      </button>
    </div>

    <!-- 骨架屏 -->
    <div v-if="store.loading" class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <SkeletonCard v-for="n in 4" :key="n" />
    </div>

    <!-- 空状态 -->
    <EmptyState v-else-if="store.docs.length === 0" title="暂无知识文档" description="点击「创建文档」构建 RAG 知识库" />

    <!-- 文档卡片列表 -->
    <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <KnowledgeDocCard
        v-for="doc in filteredDocs"
        :key="doc.id"
        :doc="doc"
        @click="openDetail(doc)"
      />
    </div>

    <!-- 创建文档模态框 -->
    <CreateDocModal
      v-if="showCreateModal"
      @close="showCreateModal = false"
      @created="onCreated"
    />

    <!-- 文档详情模态框 -->
    <DocDetailModal
      v-if="detailDoc"
      :doc="detailDoc"
      @close="detailDoc = null"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useKnowledgeStore } from '../stores/knowledge'
import KnowledgeDocCard from '../components/KnowledgeDocCard.vue'
import CreateDocModal from '../components/CreateDocModal.vue'
import DocDetailModal from '../components/DocDetailModal.vue'
import SkeletonCard from '../components/SkeletonCard.vue'
import EmptyState from '../components/EmptyState.vue'

const store = useKnowledgeStore()
const searchQuery = ref('')
const showCreateModal = ref(false)
const detailDoc = ref(null)

onMounted(() => store.fetchAll())

const filteredDocs = computed(() => {
  if (!searchQuery.value.trim()) return store.docs
  const q = searchQuery.value.trim().toLowerCase()
  return store.docs.filter(d => d.title.toLowerCase().includes(q))
})

function openDetail(doc) {
  detailDoc.value = doc
}

function onCreated() {
  showCreateModal.value = false
  store.fetchAll()
}
</script>
```

Key changes from original:
- Removed: `newTitle`, `newSourceType`, `creating`, `autoFileInput`, `pendingDocId` refs
- Removed: `createDoc()`, `onAutoFileSelected()`, `onFileSelected()` functions
- Removed: inline form, hidden file input, `<DocUploadZone>` usage
- Added: `searchQuery`, `showCreateModal`, `detailDoc` refs
- Added: `filteredDocs` computed, `openDetail()`, `onCreated()`
- Used `<CreateDocModal>` and `<DocDetailModal>` components

- [ ] **Step 2: Commit**

```bash
cd D:\DA-ZONG-project && git add frontend/src/views/KnowledgePage.vue && git commit -m "feat: redesign KnowledgePage with search bar and create button layout"
```

---

### Task 6: CreateDocModal.vue — new component

**Files:**
- Create: `frontend/src/components/CreateDocModal.vue`

- [ ] **Step 1: Create CreateDocModal.vue**

```vue
<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/30 backdrop-blur-sm" @click.self="$emit('close')">
      <div class="glass-panel p-6 w-full max-w-lg mx-4 max-h-[90vh] overflow-y-auto">
        <h3 class="text-[18px] font-semibold text-text-primary mb-5">创建知识文档</h3>

        <!-- 标题 -->
        <label class="block text-[13px] font-medium text-text-primary mb-1.5">文档标题</label>
        <input
          v-model="title"
          placeholder="输入文档标题"
          class="w-full px-4 py-2 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-2 focus:ring-accent/40 mb-4"
        />

        <!-- 来源类型 -->
        <label class="block text-[13px] font-medium text-text-primary mb-1.5">来源类型</label>
        <select
          v-model="sourceType"
          class="w-full px-4 py-2 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary focus:outline-none focus:ring-2 focus:ring-accent/40 mb-4"
        >
          <option value="法规">法规</option>
          <option value="企业合同知识库">企业合同知识库</option>
          <option value="行业案例">行业案例</option>
        </select>

        <!-- 上传文件 -->
        <div
          @dragover.prevent="dragOver = true"
          @dragleave="dragOver = false"
          @drop.prevent="handleDrop"
          @click="$refs.fileInput.click()"
          :class="[
            'border border-dashed rounded-xl p-6 text-center cursor-pointer transition-colors mb-2',
            dragOver ? 'border-accent bg-accent/5' : 'border-black/10 hover:border-black/20'
          ]"
        >
          <p class="text-[13px] text-text-secondary">拖拽文件到此处，或点击选择</p>
          <p class="text-[12px] text-text-placeholder mt-1">支持 .txt / .docx / .pdf</p>
          <p v-if="file" class="text-[13px] text-accent mt-2 font-medium">{{ file.name }}</p>
          <input ref="fileInput" type="file" accept=".txt,.docx,.pdf" class="hidden" @change="handleFileChange" />
        </div>

        <div class="text-center text-[12px] text-text-placeholder mb-4">或</div>

        <!-- 粘贴文本 -->
        <label class="block text-[13px] font-medium text-text-primary mb-1.5">粘贴文本</label>
        <textarea
          v-model="pastedText"
          placeholder="将文档正文粘贴到此处..."
          class="w-full px-4 py-3 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-2 focus:ring-accent/40 resize-y"
          rows="6"
        ></textarea>

        <!-- 按钮 -->
        <div class="flex justify-end gap-3 mt-5">
          <button
            @click="$emit('close')"
            class="px-4 py-2 text-[14px] text-text-secondary hover:text-text-primary transition-colors"
          >取消</button>
          <button
            @click="handleSubmit"
            :disabled="!canSubmit || submitting"
            class="px-5 py-2 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors disabled:opacity-50"
          >
            {{ submitLabel }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useKnowledgeStore } from '../stores/knowledge'

const emit = defineEmits(['close', 'created'])
const store = useKnowledgeStore()

const title = ref('')
const sourceType = ref('法规')
const file = ref(null)
const pastedText = ref('')
const dragOver = ref(false)
const submitting = ref(false)
const step = ref('')  // '' | 'creating' | 'uploading' | 'indexing'

const canSubmit = computed(() => {
  return title.value.trim() && (file.value || pastedText.value.trim())
})

const submitLabel = computed(() => {
  if (!submitting.value) return '创建并入库'
  if (step.value === 'creating') return '创建中...'
  if (step.value === 'uploading') return '上传中...'
  if (step.value === 'indexing') return '索引中...'
  return '创建并入库'
})

function handleDrop(e) {
  dragOver.value = false
  const f = e.dataTransfer.files[0]
  if (f) file.value = f
}

function handleFileChange(e) {
  const f = e.target.files[0]
  if (f) file.value = f
}

async function handleSubmit() {
  submitting.value = true
  try {
    // 1. 创建文档
    step.value = 'creating'
    const payload = { title: title.value.trim(), source_type: sourceType.value }
    if (!file.value && pastedText.value.trim()) {
      payload.raw_text = pastedText.value.trim()
    }
    const doc = await store.create(payload)

    // 2. 上传文件（如有）
    if (file.value) {
      step.value = 'uploading'
      await store.uploadFile(doc.id, file.value)
    }

    // 3. 索引
    step.value = 'indexing'
    await store.indexDoc(doc.id)

    emit('created')
  } catch (e) {
    // 错误由 store 的 toast 或全局处理
  } finally {
    submitting.value = false
    step.value = ''
  }
}
</script>
```

- [ ] **Step 2: Commit**

```bash
cd D:\DA-ZONG-project && git add frontend/src/components/CreateDocModal.vue && git commit -m "feat: add CreateDocModal with file upload and text paste support"
```

---

### Task 7: DocDetailModal.vue — new component

**Files:**
- Create: `frontend/src/components/DocDetailModal.vue`

- [ ] **Step 1: Create DocDetailModal.vue**

```vue
<template>
  <Teleport to="body">
    <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/30 backdrop-blur-sm" @click.self="$emit('close')">
      <div class="glass-panel p-6 w-full max-w-2xl mx-4 max-h-[85vh] flex flex-col">
        <!-- 头部 -->
        <div class="flex items-start justify-between mb-2">
          <h3 class="text-[18px] font-semibold text-text-primary pr-4">{{ doc.title }}</h3>
          <button @click="$emit('close')" class="text-text-placeholder hover:text-text-primary transition-colors shrink-0">&times;</button>
        </div>
        <div class="flex items-center gap-2 mb-4">
          <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ doc.source_type }}</span>
          <span :class="['text-[12px] px-2 py-0.5 rounded-full', doc.indexed ? 'bg-risk-low/10 text-risk-low' : 'bg-black/4 text-text-placeholder']">
            {{ doc.indexed ? '已索引' : '未索引' }}
          </span>
          <span v-if="doc.chunk_count" class="text-[12px] text-text-placeholder">{{ doc.chunk_count }} 个分块</span>
        </div>

        <!-- 正文 -->
        <div class="flex-1 overflow-y-auto mb-4">
          <div v-if="loading" class="text-[14px] text-text-placeholder text-center py-8">加载中...</div>
          <div v-else-if="error" class="text-[14px] text-red-500 text-center py-8">{{ error }}</div>
          <pre class="text-[13px] text-text-primary whitespace-pre-wrap font-sans leading-relaxed">{{ content }}</pre>
        </div>

        <!-- 下载按钮 -->
        <button
          v-if="content"
          @click="handleDownload"
          class="self-center px-5 py-2 text-[14px] font-medium border border-black/10 rounded-btn text-text-primary hover:bg-black/5 transition-colors"
        >下载文件</button>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { ref, watch } from 'vue'
import { useKnowledgeStore } from '../stores/knowledge'

const props = defineProps({
  doc: { type: Object, required: true }
})
defineEmits(['close'])

const store = useKnowledgeStore()
const content = ref('')
const loading = ref(false)
const error = ref('')

watch(() => props.doc.id, fetchContent, { immediate: true })

async function fetchContent() {
  loading.value = true
  error.value = ''
  try {
    const data = await store.fetchContent(props.doc.id)
    content.value = data.raw_text
  } catch (e) {
    error.value = '暂无正文内容'
    content.value = ''
  } finally {
    loading.value = false
  }
}

function handleDownload() {
  const blob = new Blob([content.value], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = (props.doc.title || 'document') + '.txt'
  a.click()
  URL.revokeObjectURL(url)
}
</script>
```

- [ ] **Step 2: Commit**

```bash
cd D:\DA-ZONG-project && git add frontend/src/components/DocDetailModal.vue && git commit -m "feat: add DocDetailModal for document content viewing and download"
```

---

### Task 8: KnowledgeDocCard.vue — clickable card, remove upload entry

**Files:**
- Modify: `frontend/src/components/KnowledgeDocCard.vue`

- [ ] **Step 1: Rewrite KnowledgeDocCard.vue**

```vue
<template>
  <div
    @click="$emit('click')"
    class="glass-panel p-5 cursor-pointer hover:shadow-md transition-shadow"
  >
    <div class="flex items-start justify-between mb-3">
      <h3 class="text-[16px] font-semibold text-text-primary">{{ doc.title }}</h3>
      <span :class="['text-[11px] px-2 py-0.5 rounded-full shrink-0', indexedClass]">
        {{ doc.indexed ? '已索引' : '未索引' }}
      </span>
    </div>
    <div class="flex items-center gap-2 mb-3">
      <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ doc.source_type }}</span>
      <span v-if="doc.chunk_count" class="text-[12px] text-text-placeholder font-numbers">{{ doc.chunk_count }} 个分块</span>
    </div>
    <div class="flex items-center gap-2" @click.stop>
      <label class="text-[12px] text-text-placeholder hover:text-text-secondary cursor-pointer transition-colors">
        {{ doc.indexed ? '重新上传' : '上传文件' }}
        <input type="file" accept=".txt,.docx,.pdf" class="hidden" @change="handleUpload" />
      </label>
      <button
        v-if="doc.has_file && !doc.indexed"
        @click="handleIndex"
        :disabled="indexing"
        class="text-[13px] text-accent-link hover:underline"
      >
        {{ indexing ? '索引中...' : '索引' }}
      </button>
    </div>
    <Toast :message="toastMsg" :type="toastType" :show="toastShow" @close="toastShow = false" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useKnowledgeStore } from '../stores/knowledge'
import Toast from './Toast.vue'

const props = defineProps({ doc: Object })
defineEmits(['click'])
const store = useKnowledgeStore()
const indexing = ref(false)
const toastMsg = ref('')
const toastType = ref('info')
const toastShow = ref(false)

const indexedClass = props.doc.indexed ? 'bg-risk-low/10 text-risk-low' : 'bg-black/4 text-text-placeholder'

async function handleUpload(e) {
  const file = e.target.files[0]
  if (!file) return
  try {
    await store.uploadFile(props.doc.id, file)
  } catch (err) {
    toastMsg.value = err.message || '上传失败'
    toastType.value = 'error'
    toastShow.value = true
  }
}

async function handleIndex() {
  indexing.value = true
  try {
    await store.indexDoc(props.doc.id)
  } catch (err) {
    toastMsg.value = err.message || '索引失败'
    toastType.value = 'error'
    toastShow.value = true
  } finally {
    indexing.value = false
  }
}
</script>
```

Key changes from original:
- Card root `<div>` now has `@click="$emit('click')"`, `cursor-pointer`, `hover:shadow-md`
- Added `defineEmits(['click'])`
- Upload label always visible (not conditionally hidden for un-indexed docs) — shows "上传文件" when un-indexed, "重新上传" when indexed
- Index button visibility depends on `doc.has_file` (now properly returned from backend)
- Inner actions container has `@click.stop` to prevent card click when uploading/indexing
- Removed manual `props.doc.has_file = true` / `props.doc.indexed = true` mutations — store now updates local array

- [ ] **Step 2: Commit**

```bash
cd D:\DA-ZONG-project && git add frontend/src/components/KnowledgeDocCard.vue && git commit -m "feat: make KnowledgeDocCard clickable, rely on backend has_file"
```

---

### Task 9: Cleanup — remove DocUploadZone.vue

**Files:**
- Delete: `frontend/src/components/DocUploadZone.vue`

- [ ] **Step 1: Delete the file**

```bash
cd D:\DA-ZONG-project && git rm frontend/src/components/DocUploadZone.vue
```

- [ ] **Step 2: Verify no remaining references**

```bash
cd D:\DA-ZONG-project && grep -r "DocUploadZone" frontend/src/ --include="*.vue" --include="*.js"
```
Expected: no output (no remaining imports)

- [ ] **Step 3: Commit**

```bash
cd D:\DA-ZONG-project && git commit -m "refactor: remove DocUploadZone, functionality merged into CreateDocModal"
```

---

### Task 10: End-to-end verification

- [ ] **Step 1: Start backend**

```bash
cd D:\DA-ZONG-project\backend && uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Expected: server starts without import errors

- [ ] **Step 2: Test backend content endpoint**

```bash
curl -s http://127.0.0.1:8000/api/knowledge/documents/KD-0001/content | head -c 200
```
Expected: returns JSON with `doc_id`, `title`, `raw_text` fields containing the document content

- [ ] **Step 3: Test has_file in list response**

```bash
curl -s http://127.0.0.1:8000/api/knowledge/documents | python -c "import sys,json; [print(d['id'], 'has_file:', d.get('has_file')) for d in json.load(sys.stdin)]"
```
Expected: KD-0001, KD-0002, KD-0003 show `has_file: True`

- [ ] **Step 4: Build frontend**

```bash
cd D:\DA-ZONG-project\frontend && npm run build
```
Expected: build succeeds with no errors

- [ ] **Step 5: Start frontend dev server and test manually**

```bash
cd D:\DA-ZONG-project\frontend && npm run dev
```

Manual test checklist:
1. Open `http://127.0.0.1:5173/knowledge` — verify search bar + "创建文档" button at top
2. Type in search bar — verify cards filter by title in real-time
3. Click "+ 创建文档" — modal opens with title, source type, upload zone, text area
4. Fill title + paste text → "创建并入库" — verify doc appears in list as "已索引"
5. Click "+ 创建文档" → fill title + drop a file → "创建并入库" — verify doc indexed
6. Click a card — detail modal opens with full content, download button works
7. For an un-indexed doc with file — verify "索引" button is visible and works
8. Verify no duplicate entries appear

- [ ] **Step 6: Commit if any fixes needed, or confirm all good**

```bash
cd D:\DA-ZONG-project && git status
```
