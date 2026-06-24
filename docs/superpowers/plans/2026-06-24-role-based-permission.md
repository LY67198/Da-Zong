# 角色权限控制：操作入口限制 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 限制非管理员用户的审查发起、报告导出、知识库增删操作权限，按钮灰掉 + tooltip 提示。

**Architecture:** 纯前端改动，利用已有的 `useUserStore().currentUser.role` 判断是否为管理员，给 4 个文件的操作按钮添加 `disabled` + `title` 属性。角色过滤逻辑（ClausePanel）不变。

**Tech Stack:** Vue 3.5, Pinia

---

### Task 1: ReviewTab "开始审查"按钮权限

**Files:**
- Modify: `frontend/src/views/ReviewTab.vue`

- [ ] **Step 1: 添加管理员判断 + 修改按钮**

在 `<script setup>` 中导入 `useUserStore`（如未导入），添加 `isAdmin` computed。按钮已有 `:disabled="starting"`，扩展为 `:disabled="starting || !isAdmin"`，并加 `title`。

当前代码（第 29-53 行 script 部分）：

```js
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { useReviewStore } from '../stores/review'
import ReviewProgressBar from '../components/ReviewProgressBar.vue'
import ClausePanel from '../components/ClausePanel.vue'
import ReviewDetailPanel from '../components/ReviewDetailPanel.vue'

const props = defineProps({ contractId: String })
const store = useReviewStore()
const selected = ref(null)
const starting = ref(false)
const hasStarted = ref(false)
```

改为：

```js
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { useReviewStore } from '../stores/review'
import { useUserStore } from '../stores/user'
import ReviewProgressBar from '../components/ReviewProgressBar.vue'
import ClausePanel from '../components/ClausePanel.vue'
import ReviewDetailPanel from '../components/ReviewDetailPanel.vue'

const props = defineProps({ contractId: String })
const store = useReviewStore()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.currentUser.role === '管理员')
const selected = ref(null)
const starting = ref(false)
const hasStarted = ref(false)
```

按钮（第 7-14 行 template）当前：

```html
<button
  v-if="!hasStarted"
  @click="startReview"
  :disabled="starting"
  class="px-5 py-2.5 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors disabled:opacity-50"
>
  {{ starting ? '启动中...' : '开始审查' }}
</button>
```

改为：

```html
<button
  v-if="!hasStarted"
  @click="startReview"
  :disabled="starting || !isAdmin"
  :title="!isAdmin ? '仅管理员可操作' : ''"
  class="px-5 py-2.5 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors disabled:opacity-50"
>
  {{ starting ? '启动中...' : '开始审查' }}
</button>
```

- [ ] **Step 2: 验证构建通过**

```bash
cd frontend && npx vite build
```

- [ ] **Step 3: 提交**

```bash
git add frontend/src/views/ReviewTab.vue
git commit -m "feat: restrict review start button to admin only

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 2: ReportsTab 报告导出按钮权限

**Files:**
- Modify: `frontend/src/views/ReportsTab.vue`

- [ ] **Step 1: 添加管理员判断 + 修改两个导出按钮**

`useUserStore` 已导入（第 39 行），只需添加 `isAdmin` computed。两个按钮的 `:disabled="generating"` 扩展为 `:disabled="generating || !isAdmin"`，各加 `title`。

在 `<script setup>` 中，`const generating = ref(false)` 之前添加：

```js
const isAdmin = computed(() => userStore.currentUser.role === '管理员')
```

并在 `import { ref, computed, onMounted, watch } from 'vue'` 中确认 `computed` 已导入。

两个按钮（第 4-19 行）改为：

```html
<button
  @click="generateReport('md')"
  :disabled="generating || !isAdmin"
  :title="!isAdmin ? '仅管理员可操作' : ''"
  class="px-4 py-2 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors disabled:opacity-50 flex items-center gap-2"
>
  <PhFileText :size="16" />
  {{ generating ? '生成中...' : '生成 Markdown 报告' }}
</button>
<button
  @click="generateReport('docx')"
  :disabled="generating || !isAdmin"
  :title="!isAdmin ? '仅管理员可操作' : ''"
  class="px-4 py-2 text-[14px] font-medium border border-accent text-accent rounded-btn hover:bg-accent/5 transition-colors disabled:opacity-50 flex items-center gap-2"
>
  <PhFileDoc :size="16" />
  生成 Word 报告
</button>
```

- [ ] **Step 2: 验证构建通过**

```bash
cd frontend && npx vite build
```

- [ ] **Step 3: 提交**

```bash
git add frontend/src/views/ReportsTab.vue
git commit -m "feat: restrict report export buttons to admin only

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 3: KnowledgePage "创建文档"按钮权限

**Files:**
- Modify: `frontend/src/views/KnowledgePage.vue`

- [ ] **Step 1: 添加管理员判断 + 修改创建按钮**

在 `<script setup>` 中导入 `useUserStore`，添加 `isAdmin` computed。按钮加 `:disabled` 和 `title`。

当前 script（第 56-68 行）：

```js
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
```

改为：

```js
import { ref, computed, onMounted } from 'vue'
import { useKnowledgeStore } from '../stores/knowledge'
import { useUserStore } from '../stores/user'
import KnowledgeDocCard from '../components/KnowledgeDocCard.vue'
import CreateDocModal from '../components/CreateDocModal.vue'
import DocDetailModal from '../components/DocDetailModal.vue'
import SkeletonCard from '../components/SkeletonCard.vue'
import EmptyState from '../components/EmptyState.vue'

const store = useKnowledgeStore()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.currentUser.role === '管理员')
const searchQuery = ref('')
const showCreateModal = ref(false)
const detailDoc = ref(null)
```

按钮（第 14-18 行）当前：

```html
<button
  @click="showCreateModal = true"
  class="px-4 py-2 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors whitespace-nowrap"
>
  + 创建文档
</button>
```

改为：

```html
<button
  @click="showCreateModal = true"
  :disabled="!isAdmin"
  :title="!isAdmin ? '仅管理员可操作' : ''"
  class="px-4 py-2 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors whitespace-nowrap disabled:opacity-50"
>
  + 创建文档
</button>
```

- [ ] **Step 2: 验证构建通过**

```bash
cd frontend && npx vite build
```

- [ ] **Step 3: 提交**

```bash
git add frontend/src/views/KnowledgePage.vue
git commit -m "feat: restrict knowledge create button to admin only

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```

---

### Task 4: KnowledgeDocCard 上传/索引/删除按钮权限

**Files:**
- Modify: `frontend/src/components/KnowledgeDocCard.vue`

- [ ] **Step 1: 添加管理员判断**

在 `<script setup>` 中导入 `useUserStore`，添加 `isAdmin` computed。

当前 script（第 80-93 行）：

```js
import { ref, computed } from 'vue'
import { useKnowledgeStore } from '../stores/knowledge'
import { PhX } from '@phosphor-icons/vue'
import Toast from './Toast.vue'

const props = defineProps({ doc: Object })
defineEmits(['click'])
const store = useKnowledgeStore()
const indexing = ref(false)
const showConfirm = ref(false)
const deleting = ref(false)
const toastMsg = ref('')
const toastType = ref('info')
const toastShow = ref(false)
```

改为：

```js
import { ref, computed } from 'vue'
import { useKnowledgeStore } from '../stores/knowledge'
import { useUserStore } from '../stores/user'
import { PhX } from '@phosphor-icons/vue'
import Toast from './Toast.vue'

const props = defineProps({ doc: Object })
defineEmits(['click'])
const store = useKnowledgeStore()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.currentUser.role === '管理员')
const indexing = ref(false)
const showConfirm = ref(false)
const deleting = ref(false)
const toastMsg = ref('')
const toastType = ref('info')
const toastShow = ref(false)
```

- [ ] **Step 2: 修改上传 label 为禁用态**

上传 label（第 17-19 行）当前：

```html
<label class="text-[12px] text-text-placeholder hover:text-text-secondary cursor-pointer transition-colors">
  {{ doc.indexed ? '重新上传' : '上传文件' }}
  <input type="file" accept=".txt,.docx,.pdf" class="hidden" @change="handleUpload" />
</label>
```

改为：

```html
<label
  :class="[
    'text-[12px] transition-colors',
    isAdmin ? 'text-text-placeholder hover:text-text-secondary cursor-pointer' : 'text-text-placeholder/40 cursor-not-allowed'
  ]"
  :title="!isAdmin ? '仅管理员可操作' : ''"
>
  {{ doc.indexed ? '重新上传' : '上传文件' }}
  <input v-if="isAdmin" type="file" accept=".txt,.docx,.pdf" class="hidden" @change="handleUpload" />
</label>
```

- [ ] **Step 3: 修改索引按钮为禁用态**

索引按钮（第 21-28 行）当前：

```html
<button
  v-if="doc.has_file && !doc.indexed"
  @click="handleIndex"
  :disabled="indexing"
  class="text-[13px] text-accent-link hover:underline"
>
  {{ indexing ? '索引中...' : '索引' }}
</button>
```

改为：

```html
<button
  v-if="doc.has_file && !doc.indexed"
  @click="handleIndex"
  :disabled="indexing || !isAdmin"
  :title="!isAdmin ? '仅管理员可操作' : ''"
  :class="['text-[13px]', isAdmin ? 'text-accent-link hover:underline' : 'text-text-placeholder/40 cursor-not-allowed']"
>
  {{ indexing ? '索引中...' : '索引' }}
</button>
```

- [ ] **Step 4: 修改删除按钮为禁用态**

删除按钮（第 32-39 行）当前：

```html
<button
  v-if="!indexing"
  @click.stop="showConfirm = true"
  class="absolute top-2 right-2 w-7 h-7 rounded-btn text-text-placeholder hover:text-risk-high hover:bg-risk-high/10 transition-all opacity-0 group-hover:opacity-100 flex items-center justify-center"
  title="删除文档"
>
  <PhX :size="14" />
</button>
```

改为：

```html
<button
  v-if="!indexing"
  @click.stop="isAdmin && (showConfirm = true)"
  :disabled="!isAdmin"
  :class="[
    'absolute top-2 right-2 w-7 h-7 rounded-btn transition-all opacity-0 group-hover:opacity-100 flex items-center justify-center',
    isAdmin ? 'text-text-placeholder hover:text-risk-high hover:bg-risk-high/10 cursor-pointer' : 'text-text-placeholder/30 cursor-not-allowed'
  ]"
  :title="isAdmin ? '删除文档' : '仅管理员可操作'"
>
  <PhX :size="14" />
</button>
```

- [ ] **Step 5: 验证构建通过**

```bash
cd frontend && npx vite build
```

- [ ] **Step 6: 提交**

```bash
git add frontend/src/components/KnowledgeDocCard.vue
git commit -m "feat: restrict knowledge upload/index/delete to admin only

Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"
```
