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
