<template>
  <div class="max-h-[calc(100dvh-340px)] overflow-y-auto space-y-1 pr-2">
    <div
      v-for="(result, idx) in store.results"
      :key="result.clause_id"
      @click="emit('select', result)"
      :class="[
        'px-4 py-3 rounded-btn cursor-pointer transition-colors',
        selectedId === result.id
          ? 'bg-accent/10 border border-accent/20'
          : 'hover:bg-black/3 border border-transparent'
      ]"
    >
      <div class="flex items-center gap-2">
        <PhCircle
          v-if="result.risk_level === '无明显风险'"
          :size="16"
          weight="fill"
          class="text-risk-low"
        />
        <PhWarning
          v-else-if="result.risk_level === '高'"
          :size="16"
          weight="fill"
          class="text-risk-high"
        />
        <PhWarning
          v-else-if="result.risk_level === '中'"
          :size="16"
          weight="fill"
          class="text-risk-medium"
        />
        <PhInfo v-else :size="16" weight="fill" class="text-risk-low" />
        <span class="text-[14px] text-text-primary truncate">条款 #{{ idx + 1 }}</span>
        <span
          v-if="result.risk_level !== '无明显风险'"
          :class="[
            'text-[11px] px-1.5 py-0.5 rounded-full font-medium ml-auto',
            riskBadgeClass(result.risk_level)
          ]"
        >
          {{ result.risk_level }}风险
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { useReviewStore } from '../stores/review'
import { PhCircle, PhWarning, PhInfo } from '@phosphor-icons/vue'

defineProps({ selectedId: String })
const emit = defineEmits(['select'])
const store = useReviewStore()

function riskBadgeClass(level) {
  return {
    '高': 'text-risk-high bg-risk-high/8',
    '中': 'text-risk-medium bg-risk-medium/8',
    '低': 'text-risk-low bg-risk-low/8',
  }[level] || ''
}
</script>
