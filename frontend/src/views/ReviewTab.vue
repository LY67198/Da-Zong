<template>
  <div>
    <ReviewProgressBar />

    <div v-if="store.results.length === 0 && !store.isRunning" class="text-center py-10">
      <!-- 审查失败：可重新审查 -->
      <template v-if="contractFailed">
        <p class="text-text-secondary text-[14px] mb-4">审查任务失败，可重新发起审查</p>
        <button
          @click="startReview"
          :disabled="starting || !isAdmin"
          :title="!isAdmin ? '仅管理员可操作' : ''"
          class="px-5 py-2.5 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors disabled:opacity-50"
        >
          {{ starting ? '启动中...' : '重新审查' }}
        </button>
      </template>
      <!-- 尚未开始 -->
      <template v-else-if="!hasStarted">
        <p class="text-text-secondary text-[14px] mb-4">尚未开始审查</p>
        <button
          @click="startReview"
          :disabled="starting || !isAdmin"
          :title="!isAdmin ? '仅管理员可操作' : ''"
          class="px-5 py-2.5 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors disabled:opacity-50"
        >
          {{ starting ? '启动中...' : '开始审查' }}
        </button>
      </template>
      <p v-else class="text-text-placeholder text-[14px]">暂无审查数据</p>
    </div>

    <div v-else class="flex gap-6">
      <div class="w-[38%] shrink-0">
        <ClausePanel :selected-id="selected?.id" @select="selected = $event" />
      </div>
      <div class="flex-1">
        <!-- 审查失败提示（有旧结果时显示） -->
        <div v-if="contractFailed" class="mb-3 flex items-center justify-between p-3 bg-amber-50 border border-amber-200 rounded-lg">
          <span class="text-[13px] text-amber-700">审查任务失败，可重新发起审查</span>
          <button
            @click="startReview"
            :disabled="starting || !isAdmin"
            :title="!isAdmin ? '仅管理员可操作' : ''"
            class="px-3 py-1.5 text-[12px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors disabled:opacity-50"
          >
            {{ starting ? '启动中...' : '重新审查' }}
          </button>
        </div>
        <ReviewDetailPanel :result="selected" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { useReviewStore } from '../stores/review'
import { useContractsStore } from '../stores/contracts'
import { useUserStore } from '../stores/user'
import ReviewProgressBar from '../components/ReviewProgressBar.vue'
import ClausePanel from '../components/ClausePanel.vue'
import ReviewDetailPanel from '../components/ReviewDetailPanel.vue'

const props = defineProps({ contractId: String })
const store = useReviewStore()
const contractsStore = useContractsStore()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.currentUser.role === '管理员')
const contractFailed = computed(() => contractsStore.current?.status === '审查失败')
const selected = ref(null)
const starting = ref(false)
const hasStarted = ref(false)

async function startReview() {
  starting.value = true
  try {
    await store.startReview(props.contractId)
    hasStarted.value = true
  } finally {
    starting.value = false
  }
}

onMounted(async () => {
  try {
    // 尝试恢复进行中的审查 SSE 连接并拉取最新结果
    await store.resumeIfRunning(props.contractId)
    if (store.results.length > 0) hasStarted.value = true
  } catch { /* no results yet */ }
})

onBeforeUnmount(() => {
  store.stopSSE()
})

// store 更新后同步 selected，确保右侧面板拿到最新数据
watch(() => store.results, () => {
  if (selected.value) {
    const updated = store.results.find(r => r.id === selected.value.id)
    if (updated) selected.value = updated
  }
}, { deep: true })
</script>
