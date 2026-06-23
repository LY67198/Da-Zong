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

        <!-- 错误提示 -->
        <p v-if="errorMsg" class="text-[13px] text-red-500 mb-3">{{ errorMsg }}</p>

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
const step = ref('')
const errorMsg = ref('')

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
    step.value = 'creating'
    const payload = { title: title.value.trim(), source_type: sourceType.value }
    if (!file.value && pastedText.value.trim()) {
      payload.raw_text = pastedText.value.trim()
    }
    const doc = await store.create(payload)

    if (file.value) {
      step.value = 'uploading'
      await store.uploadFile(doc.id, file.value)
    }

    step.value = 'indexing'
    await store.indexDoc(doc.id)

    emit('created')
  } catch (e) {
    errorMsg.value = e.message || '操作失败，请重试'
  } finally {
    submitting.value = false
    step.value = ''
  }
}
</script>
