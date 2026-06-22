<template>
  <div v-if="store.isRunning || store.statusMessage" class="glass-panel px-6 py-3 mb-4">
    <!-- 状态文字 -->
    <div class="flex items-center justify-between mb-2 text-[13px]">
      <span class="text-text-secondary">
        {{ store.statusMessage || '准备中...' }}
      </span>
      <span v-if="store.progress.total > 0" class="text-accent font-medium font-numbers">
        {{ percent }}%
      </span>
    </div>
    <!-- 进度条 -->
    <div class="h-1.5 bg-black/5 rounded-full overflow-hidden">
      <div
        class="h-full rounded-full transition-all duration-500 ease-out"
        :class="store.isRunning ? 'bg-accent' : store.statusMessage?.includes('完成') ? 'bg-risk-low' : 'bg-risk-medium'"
        :style="{ width: `${percent}%` }"
      />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useReviewStore } from '../stores/review'

const store = useReviewStore()

const percent = computed(() => {
  if (store.progress.total === 0) return 0
  return Math.round((store.progress.completed / store.progress.total) * 100)
})
</script>
