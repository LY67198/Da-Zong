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
        :disabled="!isAdmin"
        :title="!isAdmin ? '仅管理员可操作' : ''"
        class="px-4 py-2 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors whitespace-nowrap disabled:opacity-50"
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
