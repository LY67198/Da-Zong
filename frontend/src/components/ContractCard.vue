<template>
  <div class="glass-panel p-6 block relative group">
    <router-link :to="`/contracts/${contract.id}`" class="block -m-6 mb-0">
      <div class="flex items-start justify-between mb-3 px-6 pt-6">
        <h3 class="text-[16px] font-semibold text-text-primary group-hover:text-accent-link transition-colors leading-snug line-clamp-2">
          {{ contract.title }}
        </h3>
        <span :class="statusClass" class="shrink-0 ml-2 text-[12px] px-2.5 py-1 rounded-full font-medium">
          {{ contract.status }}
        </span>
      </div>
      <div class="flex items-center gap-2 mb-4 px-6">
        <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ contract.commodity_type }}</span>
        <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ contract.contract_type }}</span>
      </div>
      <div class="flex items-center justify-between px-6 pb-6">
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

    <!-- 删除按钮 — hover 时显示 -->
    <button
      @click.prevent="isAdmin && (showConfirm = true)"
      :disabled="!isAdmin"
      :class="[
        'absolute top-2 right-2 w-7 h-7 rounded-btn transition-all opacity-0 group-hover:opacity-100 flex items-center justify-center',
        isAdmin ? 'text-text-placeholder hover:text-risk-high hover:bg-risk-high/10 cursor-pointer' : 'text-text-placeholder/30 cursor-not-allowed'
      ]"
      :title="isAdmin ? '删除合同' : '仅管理员可操作'"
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
            确定要删除合同 <strong>{{ contract.title }}</strong> 吗？
          </p>
          <div class="text-[12px] text-risk-high p-3 rounded-lg mb-5" style="background:#ffebee;">
            此操作不可撤销。该合同的所有条款、审查结果、清单和报告将被一并删除。（审计日志保留）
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
import { useContractsStore } from '../stores/contracts'
import { useUserStore } from '../stores/user'
import { PhX } from '@phosphor-icons/vue'
import Toast from './Toast.vue'

const props = defineProps({ contract: Object })
const contractsStore = useContractsStore()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.currentUser.role === '管理员')
const showConfirm = ref(false)
const deleting = ref(false)
const toastMsg = ref('')
const toastType = ref('info')
const toastShow = ref(false)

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

async function handleDelete() {
  deleting.value = true
  try {
    await contractsStore.deleteContract(props.contract.id)
    showConfirm.value = false
    toastMsg.value = `合同「${props.contract.title}」已删除`
    toastType.value = 'info'
    toastShow.value = true
  } catch (e) {
    showConfirm.value = false
    toastMsg.value = e.message || '删除失败'
    toastType.value = 'error'
    toastShow.value = true
  } finally {
    deleting.value = false
  }
}
</script>
