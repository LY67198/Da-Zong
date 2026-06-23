<template>
  <div class="glass-panel p-5">
    <div class="flex items-start justify-between mb-3">
      <h3 class="text-[16px] font-semibold text-text-primary">{{ doc.title }}</h3>
      <span :class="['text-[11px] px-2 py-0.5 rounded-full', indexedClass]">
        {{ doc.indexed ? '已索引' : '未索引' }}
      </span>
    </div>
    <div class="flex items-center gap-2 mb-3">
      <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ doc.source_type }}</span>
      <span v-if="doc.chunk_count" class="text-[12px] text-text-placeholder font-numbers">{{ doc.chunk_count }} 个分块</span>
    </div>
    <div class="flex items-center gap-2">
      <label v-if="!doc.indexed" class="text-[13px] text-accent-link hover:underline cursor-pointer">
        上传文件
        <input type="file" accept=".txt,.docx,.pdf" class="hidden" @change="handleUpload" />
      </label>
      <label v-else class="text-[12px] text-text-placeholder hover:text-text-secondary cursor-pointer transition-colors">
        重新上传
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
    props.doc.has_file = true
  } catch (e) {
    toastMsg.value = e.message || '上传失败'
    toastType.value = 'error'
    toastShow.value = true
  }
}

async function handleIndex() {
  indexing.value = true
  try {
    await store.indexDoc(props.doc.id)
    props.doc.indexed = true
  } catch (e) {
    toastMsg.value = e.message || '索引失败'
    toastType.value = 'error'
    toastShow.value = true
  } finally {
    indexing.value = false
  }
}
</script>
