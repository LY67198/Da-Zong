<template>
  <div class="max-h-[calc(100dvh-340px)] overflow-y-auto space-y-1 pr-2">
    <div
      v-for="(result, idx) in filteredResults"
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
import { computed } from 'vue'
import { useReviewStore } from '../stores/review'
import { useUserStore } from '../stores/user'
import { PhCircle, PhWarning, PhInfo } from '@phosphor-icons/vue'

defineProps({ selectedId: String })
const emit = defineEmits(['select'])
const store = useReviewStore()
const userStore = useUserStore()

// 按当前角色过滤审查结果：管理员看全部，其他人只看有关联清单的结果
const filteredResults = computed(() => {
  if (userStore.currentUser.role === '管理员') return store.results
  const roleKey = userStore.currentRoleKey
  return store.results.filter(r => r.role_checklist?.[roleKey]?.length > 0)
})

function riskBadgeClass(level) {
  return {
    '高': 'text-risk-high bg-risk-high/8',
    '中': 'text-risk-medium bg-risk-medium/8',
    '低': 'text-risk-low bg-risk-low/8',
  }[level] || ''
}
</script>
