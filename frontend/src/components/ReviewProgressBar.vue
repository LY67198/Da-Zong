<template>
  <div v-if="store.isRunning" class="glass-panel px-6 py-3 mb-4">
    <div class="flex items-center justify-between mb-2 text-[13px]">
      <span class="text-text-secondary">
        正在审查 <span class="font-numbers text-text-primary">{{ store.progress.completed }}</span> / {{ store.progress.total }} 条款
      </span>
      <span class="text-accent font-medium">{{ percent }}%</span>
    </div>
    <div class="h-1.5 bg-black/5 rounded-full overflow-hidden">
      <div
        class="h-full bg-accent rounded-full transition-all duration-500 ease-out"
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
