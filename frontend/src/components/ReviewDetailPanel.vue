<template>
  <div v-if="!result" class="glass-panel p-10 text-center">
    <p class="text-text-placeholder text-[14px]">选择左侧条款查看审查详情</p>
  </div>

  <div v-else class="glass-panel p-6">
    <!-- 风险等级 -->
    <div class="flex items-center gap-3 mb-5">
      <span :class="[
        'text-[16px] font-semibold px-4 py-1.5 rounded-full',
        riskBgClass
      ]">
        {{ result.risk_level }}风险
      </span>
      <span class="text-[14px] text-text-secondary">{{ result.risk_type }}</span>
      <span
        v-if="getPrimaryRole(result.role_checklist)"
        class="text-[12px] px-2 py-0.5 rounded-full font-medium text-text-secondary bg-black/5"
      >
        {{ getPrimaryRole(result.role_checklist) }}
      </span>
    </div>

    <!-- 问题说明 -->
    <div class="mb-5">
      <h4 class="text-[13px] font-medium text-text-secondary uppercase tracking-wide mb-2">问题说明</h4>
      <p class="text-[15px] text-text-primary leading-relaxed">{{ result.issue_summary }}</p>
    </div>

    <!-- 修改建议 -->
    <div v-if="result.suggestion" class="mb-5">
      <h4 class="text-[13px] font-medium text-text-secondary uppercase tracking-wide mb-2">修改建议</h4>
      <p class="text-[15px] text-text-primary leading-relaxed">{{ result.suggestion }}</p>
    </div>

    <div v-if="result.suggested_text" class="mb-5">
      <h4 class="text-[13px] font-medium text-text-secondary uppercase tracking-wide mb-2">建议改写</h4>
      <div class="p-4 rounded-card bg-accent/5 text-[14px] text-text-primary leading-relaxed whitespace-pre-wrap">
        {{ result.suggested_text }}
      </div>
    </div>

    <!-- 证据来源 -->
    <div v-if="result.compliance_basis?.length" class="mb-5">
      <h4 class="text-[13px] font-medium text-text-secondary uppercase tracking-wide mb-2">证据来源</h4>
      <div v-for="(src, i) in result.compliance_basis" :key="i" class="glass-panel p-4 mb-2">
        <div class="flex items-center justify-between mb-1">
          <span class="text-[13px] font-medium text-text-primary">{{ src.source_title }}</span>
          <span class="text-[12px] font-numbers text-text-placeholder">
            {{ (src.similarity * 100).toFixed(0) }}% 相似
          </span>
        </div>
        <p class="text-[13px] text-text-secondary leading-relaxed">{{ src.evidence_summary }}</p>
      </div>
    </div>

    <!-- 人工复核按钮 — 仅当前角色关联该审查结果时显示 -->
    <div v-if="result.need_human_review && canReview" class="border-t border-black/5 pt-4">
      <h4 class="text-[13px] font-medium text-text-secondary mb-3">人工复核</h4>
      <div class="flex items-center gap-2">
        <button
          v-for="opt in reviewOptions"
          :key="opt.value"
          @click="handleReview(result.id, opt.value)"
          :disabled="submitting"
          :class="[
            'px-3 py-1.5 text-[13px] rounded-btn border transition-colors',
            result.human_status === opt.value
              ? 'bg-accent text-white border-accent'
              : 'text-text-secondary border-black/10 hover:bg-black/3'
          ]"
        >
          {{ opt.label }}
        </button>
      </div>
    </div>

    <div v-if="result.human_status" class="mt-3 text-[13px] text-text-placeholder">
      当前复核状态: {{ result.human_status }}
    </div>
    <div v-if="errorMsg" class="mt-3 text-[13px] text-risk-high bg-risk-high/5 px-3 py-2 rounded-btn">
      {{ errorMsg }}
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useReviewStore } from '../stores/review'
import { useChecklistStore } from '../stores/checklist'
import { useUserStore } from '../stores/user'

const props = defineProps({ result: Object })
const store = useReviewStore()
const checklistStore = useChecklistStore()
const userStore = useUserStore()
const submitting = ref(false)

const reviewOptions = [
  { value: '已确认', label: '确认' },
  { value: '误报', label: '误报' },
  { value: '需修改', label: '需修改' },
]

// 当前角色是否有关联此审查结果的清单项（管理员可见全部）
const canReview = computed(() => {
  if (!props.result?.role_checklist) return false
  if (userStore.currentUser.role === '管理员') return true
  const roleKey = userStore.currentRoleKey
  return (props.result.role_checklist[roleKey]?.length > 0)
})

const riskBgClass = {
  '高': 'text-risk-high bg-risk-high/8',
  '中': 'text-risk-medium bg-risk-medium/8',
  '低': 'text-risk-low bg-risk-low/8',
  '无明显风险': 'text-risk-low bg-risk-low/8',
}[props.result?.risk_level] || ''

// 从 role_checklist 判定归属角色
function getPrimaryRole(checklist) {
  if (!checklist) return null
  if (checklist.legal?.length > 0) return '法务'
  if (checklist.procurement?.length > 0) return '采购'
  if (checklist.finance?.length > 0) return '财务'
  return null
}

const errorMsg = ref('')

async function handleReview(resultId, status) {
  errorMsg.value = ''
  submitting.value = true
  try {
    const updated = await store.updateResult(resultId, {
      human_status: status,
      reviewer_id: userStore.currentUser.id,
    })
    // 后端自动联动清单，前端刷新清单数据
    if (status === '已确认') {
      await checklistStore.fetch(updated.contract_id)
    }
  } catch (e) {
    errorMsg.value = e.message || '复核失败'
    console.error('handleReview failed:', e)
  } finally {
    submitting.value = false
  }
}
</script>
