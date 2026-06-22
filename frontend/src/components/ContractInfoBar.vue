<template>
  <div class="glass-panel sticky top-0 z-10 px-6 py-4 mb-6 flex items-center justify-between">
    <div class="flex items-center gap-4">
      <router-link to="/contracts" class="text-text-placeholder hover:text-text-secondary transition-colors">
        <PhCaretLeft :size="18" />
      </router-link>
      <div>
        <h1 class="text-[18px] font-semibold text-text-primary">{{ contract?.title || '加载中...' }}</h1>
        <div class="flex items-center gap-2 mt-1">
          <span class="text-[13px] text-text-secondary">{{ contract?.commodity_type }}</span>
          <span class="text-text-placeholder">/</span>
          <span class="text-[13px] text-text-secondary">{{ contract?.contract_type }}</span>
          <span class="text-text-placeholder">/</span>
          <span class="text-[13px] text-text-secondary">{{ contract?.counterparty }}</span>
        </div>
      </div>
    </div>
    <span :class="statusClass" class="text-[12px] px-3 py-1 rounded-full font-medium">
      {{ contract?.status || '' }}
    </span>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { PhCaretLeft } from '@phosphor-icons/vue'

const props = defineProps({ contract: Object })

const statusClass = computed(() => {
  const m = {
    '待解析': 'bg-black/4 text-text-secondary',
    '已解析': 'bg-accent/10 text-accent',
    '审查中': 'bg-risk-medium/10 text-risk-medium',
    '审查完成': 'bg-risk-low/10 text-risk-low',
    '复核完成': 'bg-risk-low/10 text-risk-low',
  }
  return m[props.contract?.status] || 'bg-black/4 text-text-secondary'
})
</script>
