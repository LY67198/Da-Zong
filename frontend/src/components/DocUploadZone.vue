<template>
  <div
    @dragover.prevent="dragOver = true"
    @dragleave="dragOver = false"
    @drop.prevent="handleDrop"
    @click="$refs.fileInput.click()"
    :class="[
      'glass-panel p-8 text-center cursor-pointer transition-colors mb-6',
      dragOver ? 'border-accent bg-accent/5' : 'border-dashed border-black/10'
    ]"
  >
    <PhUpload :size="28" class="text-text-placeholder mx-auto mb-3" />
    <p class="text-[14px] text-text-secondary mb-1">拖拽文件到此处上传，或点击选择</p>
    <p class="text-[12px] text-text-placeholder">支持 .txt / .docx / .pdf 文件</p>
    <input ref="fileInput" type="file" accept=".txt,.docx,.pdf" class="hidden" @change="handleChange" />
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { PhUpload } from '@phosphor-icons/vue'

const emit = defineEmits(['file-selected'])
const dragOver = ref(false)

function handleDrop(e) {
  dragOver.value = false
  const file = e.dataTransfer.files[0]
  if (file) emit('file-selected', file)
}

function handleChange(e) {
  const file = e.target.files[0]
  if (file) emit('file-selected', file)
}
</script>
