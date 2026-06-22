<template>
  <router-link :to="`/contracts/${contract.id}`" class="glass-panel p-6 block hover:shadow-[0_2px_8px_rgba(0,0,0,0.06)] transition-shadow group">
    <div class="flex items-start justify-between mb-3">
      <h3 class="text-[16px] font-semibold text-text-primary group-hover:text-accent-link transition-colors leading-snug line-clamp-2">
        {{ contract.title }}
      </h3>
      <span :class="statusClass" class="shrink-0 ml-2 text-[12px] px-2.5 py-1 rounded-full font-medium">
        {{ contract.status }}
      </span>
    </div>
    <div class="flex items-center gap-2 mb-4">
      <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ contract.commodity_type }}</span>
      <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ contract.contract_type }}</span>
    </div>
    <div class="flex items-center justify-between">
      <div class="flex items-center gap-3">
        <span v-if="contract.risk_count > 0" class="flex items-center gap-1.5 text-[13px]">
          <span class="w-2 h-2 rounded-full bg-risk-high" />
          <span class="text-text-secondary font-mono">{{ contract.risk_count }} 个风险</span>
        </span>
        <span v-else class="text-[13px] text-text-placeholder">暂无风险</span>
      </div>
      <span class="text-[13px] text-text-placeholder">{{ formatDate(contract.created_at) }}</span>
    </div>
  </router-link>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({ contract: Object })

const statusClass = computed(() => {
  const m = {
    '待解析': 'bg-black/4 text-text-secondary',
    '已解析': 'bg-accent/10 text-accent',
    '审查中': 'bg-risk-medium/10 text-risk-medium',
    '审查完成': 'bg-risk-low/10 text-risk-low',
    '复核完成': 'bg-risk-low/10 text-risk-low',
  }
  return m[props.contract.status] || 'bg-black/4 text-text-secondary'
})

function formatDate(s) {
  if (!s) return ''
  return new Date(s).toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })
}
</script>
