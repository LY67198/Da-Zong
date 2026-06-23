<template>
  <div>
    <h2 class="text-[24px] font-semibold text-text-primary mb-6">知识库管理</h2>

    <!-- 新建文档表单 -->
    <div class="glass-panel p-5 mb-6">
      <div class="flex items-end gap-3">
        <div class="flex-1">
          <label class="block text-[13px] font-medium text-text-primary mb-1.5">文档标题</label>
          <input
            v-model="newTitle"
            placeholder="输入知识文档标题"
            class="w-full px-4 py-2 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-2 focus:ring-accent/40"
          />
        </div>
        <div>
          <label class="block text-[13px] font-medium text-text-primary mb-1.5">来源类型</label>
          <select
            v-model="newSourceType"
            class="px-4 py-2 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary focus:outline-none focus:ring-2 focus:ring-accent/40"
          >
            <option value="法规">法规</option>
            <option value="企业合同知识库">企业合同知识库</option>
            <option value="行业案例">行业案例</option>
          </select>
        </div>
        <button
          @click="createDoc"
          :disabled="!newTitle.trim() || creating"
          class="px-4 py-2 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors disabled:opacity-50"
        >
          {{ creating ? '创建中...' : '创建文档' }}
        </button>
      </div>
    </div>

    <!-- 新建后自动弹出文件选择（隐藏 input） -->
    <input ref="autoFileInput" type="file" accept=".txt,.docx,.pdf" class="hidden" @change="onAutoFileSelected" />

    <!-- 上传区 -->
    <DocUploadZone @file-selected="onFileSelected" />

    <!-- 列表 -->
    <div v-if="store.loading" class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <SkeletonCard v-for="n in 4" :key="n" />
    </div>

    <EmptyState v-else-if="store.docs.length === 0" title="暂无知识文档" description="创建或上传知识文档以构建 RAG 知识库" />

    <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <KnowledgeDocCard v-for="doc in store.docs" :key="doc.id" :doc="doc" />
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useKnowledgeStore } from '../stores/knowledge'
import DocUploadZone from '../components/DocUploadZone.vue'
import KnowledgeDocCard from '../components/KnowledgeDocCard.vue'
import SkeletonCard from '../components/SkeletonCard.vue'
import EmptyState from '../components/EmptyState.vue'

const store = useKnowledgeStore()
const newTitle = ref('')
const newSourceType = ref('法规')
const creating = ref(false)
const autoFileInput = ref(null)
// 暂存刚创建的文档 ID，供文件选择后关联
const pendingDocId = ref(null)

onMounted(() => store.fetchAll())

async function createDoc() {
  creating.value = true
  try {
    const doc = await store.create({ title: newTitle.value, source_type: newSourceType.value })
    newTitle.value = ''
    // 自动弹出文件选择框
    pendingDocId.value = doc.id
    autoFileInput.value?.click()
  } catch { /* handled by store */ }
  finally { creating.value = false }
}

async function onAutoFileSelected(e) {
  const file = e.target.files[0]
  if (!file || !pendingDocId.value) return
  try {
    await store.uploadFile(pendingDocId.value, file)
    await store.fetchAll()
  } catch { /* handled upstream */ }
  finally {
    pendingDocId.value = null
    // 清空 input 以便重复选同一个文件
    e.target.value = ''
  }
}

async function onFileSelected(file) {
  try {
    const doc = await store.create({ title: file.name, source_type: '法规' })
    await store.uploadFile(doc.id, file)
    await store.fetchAll()
  } catch { /* handled upstream */ }
}
</script>
