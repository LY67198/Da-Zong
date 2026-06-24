<template>
  <div
    @click="$emit('click')"
    class="glass-panel p-5 cursor-pointer hover:shadow-md transition-shadow relative group"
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
      <button
        v-if="doc.has_file && !doc.indexed"
        @click="handleIndex"
        :disabled="indexing || !isAdmin"
        :title="!isAdmin ? '仅管理员可操作' : ''"
        :class="['text-[13px]', isAdmin ? 'text-accent-link hover:underline' : 'text-text-placeholder/40 cursor-not-allowed']"
      >
        {{ indexing ? '索引中...' : '索引' }}
      </button>
    </div>

    <!-- 删除按钮 — hover 时显示 -->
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

    <!-- 确认弹窗 -->
    <Teleport to="body">
      <div
        v-if="showConfirm"
        class="fixed inset-0 z-50 flex items-center justify-center bg-black/30"
        @click.self="showConfirm = false"
      >
        <div class="bg-white rounded-xl shadow-[0_4px_24px_rgba(0,0,0,0.15)] p-6 w-[380px] max-w-[90vw]">
          <h3 class="text-[16px] font-semibold text-text-primary mb-2">确认删除</h3>
          <p class="text-[13px] text-text-secondary mb-2">
            确定要删除知识文档 <strong>{{ doc.title }}</strong> 吗？
          </p>
          <div class="text-[12px] text-risk-high p-3 rounded-lg mb-5" style="background:#ffebee;">
            此操作不可撤销。该文档的所有向量索引数据将被一并删除。
          </div>
          <div class="flex gap-2 justify-end">
            <button
              @click="showConfirm = false"
              class="px-4 py-2 text-[13px] border border-black/10 rounded-btn bg-white hover:bg-black/5 transition-colors"
            >
              取消
            </button>
            <button
              @click="handleDelete"
              :disabled="deleting"
              class="px-4 py-2 text-[13px] rounded-btn text-white transition-colors disabled:opacity-50"
              style="background:#c62828;"
            >
              {{ deleting ? '删除中...' : '确认删除' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>

    <Toast :message="toastMsg" :type="toastType" :show="toastShow" @close="toastShow = false" />
  </div>
</template>

<script setup>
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

const indexedClass = computed(() =>
  props.doc.indexed ? 'bg-risk-low/10 text-risk-low' : 'bg-black/4 text-text-placeholder'
)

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

async function handleDelete() {
  deleting.value = true
  try {
    await store.remove(props.doc.id)
    showConfirm.value = false
    toastMsg.value = `知识文档「${props.doc.title}」已删除`
    toastType.value = 'info'
    toastShow.value = true
  } catch (err) {
    showConfirm.value = false
    toastMsg.value = err.message || '删除失败'
    toastType.value = 'error'
    toastShow.value = true
  } finally {
    deleting.value = false
  }
}
</script>
