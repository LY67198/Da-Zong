<template>
  <div class="border-b border-black/5 py-3">
    <div class="flex items-center gap-4">
      <span class="text-[13px] text-text-primary flex-1 min-w-0 truncate">{{ item.description }}</span>
      <span :class="riskClass" class="text-[12px] font-medium shrink-0">{{ item.risk_level || '-' }}</span>
      <span :class="statusClass" class="text-[12px] px-2 py-0.5 rounded-full font-medium shrink-0">
        {{ statusLabel }}
      </span>
      <button
        v-if="item.status !== '已确认'"
        @click="expanded = !expanded"
        class="text-[13px] text-accent-link hover:underline shrink-0"
      >
        {{ expanded ? '收起' : '复核' }}
      </button>
    </div>

    <!-- 展开复核区 -->
    <div v-if="expanded" class="mt-3 pl-2 border-l-2 border-accent/20">
      <div class="flex items-center gap-2 mb-2">
        <button
          v-for="opt in statusOptions"
          :key="opt.value"
          @click="pendingStatus = opt.value"
          :class="[
            'px-2.5 py-1 text-[12px] rounded-btn border transition-colors',
            pendingStatus === opt.value ? 'bg-accent text-white border-accent' : 'text-text-secondary border-black/10 hover:bg-black/3'
          ]"
        >
          {{ opt.label }}
        </button>
      </div>
      <div class="flex items-center gap-2">
        <input
          v-model="note"
          placeholder="备注（可选）"
          class="flex-1 px-3 py-1.5 text-[13px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-1 focus:ring-accent/40"
        />
        <button
          @click="handleSave"
          :disabled="saving"
          class="px-3 py-1.5 text-[13px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover disabled:opacity-50"
        >
          {{ saving ? '...' : '保存' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useChecklistStore } from '../stores/checklist'
import { useUserStore } from '../stores/user'

const props = defineProps({ item: Object })
const store = useChecklistStore()
const userStore = useUserStore()

const expanded = ref(false)
const pendingStatus = ref(props.item.status)
const note = ref(props.item.note || '')
const saving = ref(false)

const statusOptions = [
  { value: '待确认', label: '待确认' },
  { value: '已确认', label: '已确认' },
  { value: '需修改', label: '需修改' },
  { value: '不适用', label: '不适用' },
]

const statusLabel = {
  '待确认': '待确认', '已确认': '已确认', '需修改': '需修改', '不适用': '不适用',
}[props.item.status] || props.item.status

const statusClass = {
  '待确认': 'bg-black/4 text-text-secondary',
  '已确认': 'bg-risk-low/10 text-risk-low',
  '需修改': 'bg-risk-medium/10 text-risk-medium',
  '不适用': 'bg-black/4 text-text-placeholder',
}[props.item.status] || 'bg-black/4 text-text-secondary'

const riskClass = {
  '高': 'text-risk-high', '中': 'text-risk-medium', '低': 'text-risk-low',
}[props.item.risk_level] || 'text-text-placeholder'

async function handleSave() {
  saving.value = true
  try {
    await store.updateItem(props.item.id, {
      status: pendingStatus.value,
      reviewer_id: userStore.currentUser.id,
      note: note.value,
    })
    expanded.value = false
  } finally {
    saving.value = false
  }
}
</script>
