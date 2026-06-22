<template>
  <div>
    <h2 class="text-[24px] font-semibold text-text-primary mb-6">审计日志</h2>

    <AuditFilterBar :filters="filters" @search="fetchLogs(1)" @reset="resetFilters" />

    <div v-if="store.loading" class="glass-panel p-6">
      <SkeletonTable :rows="8" :cols="5" />
    </div>

    <EmptyState v-else-if="store.logs.length === 0" title="暂无审计日志" description="系统中暂无审计记录" />

    <div v-else class="glass-panel overflow-hidden">
      <div class="overflow-x-auto">
        <table class="w-full">
          <thead>
            <tr class="border-b border-black/5">
              <th class="text-left text-[12px] font-medium text-text-placeholder uppercase tracking-wide px-5 py-3">时间</th>
              <th class="text-left text-[12px] font-medium text-text-placeholder uppercase tracking-wide px-5 py-3">事件类型</th>
              <th class="text-left text-[12px] font-medium text-text-placeholder uppercase tracking-wide px-5 py-3">操作人</th>
              <th class="text-left text-[12px] font-medium text-text-placeholder uppercase tracking-wide px-5 py-3">合同 ID</th>
              <th class="text-left text-[12px] font-medium text-text-placeholder uppercase tracking-wide px-5 py-3">详情</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="log in store.logs"
              :key="log.id"
              class="border-b border-black/3 hover:bg-black/2 transition-colors"
            >
              <td class="px-5 py-3 text-[13px] text-text-secondary font-numbers">{{ formatDate(log.timestamp) }}</td>
              <td class="px-5 py-3 text-[13px]">
                <span :class="eventClass(log.event_type)" class="px-2 py-0.5 rounded-full text-[12px]">
                  {{ eventLabel(log.event_type) }}
                </span>
              </td>
              <td class="px-5 py-3 text-[13px] text-text-secondary font-numbers">{{ log.actor_id }}</td>
              <td class="px-5 py-3 text-[13px] text-text-secondary font-numbers">{{ log.contract_id || '-' }}</td>
              <td class="px-5 py-3 text-[13px] text-text-secondary max-w-[200px] truncate">{{ log.detail || '-' }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 分页 -->
      <div class="flex items-center justify-between px-5 py-3 border-t border-black/5">
        <span class="text-[13px] text-text-placeholder">共 {{ store.total }} 条</span>
        <div class="flex items-center gap-1">
          <button
            v-for="p in totalPages"
            :key="p"
            @click="fetchLogs(p)"
            :class="[
              'w-8 h-8 text-[13px] rounded-btn transition-colors',
              p === page ? 'bg-accent text-white' : 'text-text-secondary hover:bg-black/5'
            ]"
          >
            {{ p }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref, computed, onMounted } from 'vue'
import { useAuditStore } from '../stores/audit'
import AuditFilterBar from '../components/AuditFilterBar.vue'
import SkeletonTable from '../components/SkeletonTable.vue'
import EmptyState from '../components/EmptyState.vue'

const store = useAuditStore()
const page = ref(1)
const pageSize = 20

const filters = reactive({
  contract_id: '',
  event_type: '',
  actor_id: '',
})

const totalPages = computed(() => Math.ceil(store.total / pageSize) || 1)

function fetchLogs(p) {
  page.value = p
  const params = { page: p, page_size: pageSize }
  if (filters.contract_id) params.contract_id = filters.contract_id
  if (filters.event_type) params.event_type = filters.event_type
  if (filters.actor_id) params.actor_id = filters.actor_id
  store.fetch(params)
}

function resetFilters() {
  filters.contract_id = ''
  filters.event_type = ''
  filters.actor_id = ''
  fetchLogs(1)
}

function eventLabel(type) {
  return {
    task_created: '审查任务创建', task_completed: '审查任务完成', task_failed: '审查任务失败',
    result_updated: '复核结果更新', checklist_updated: '清单项更新', report_generated: '报告生成',
  }[type] || type
}

function eventClass(type) {
  return {
    task_created: 'bg-accent/10 text-accent', task_completed: 'bg-risk-low/10 text-risk-low',
    task_failed: 'bg-risk-high/10 text-risk-high', result_updated: 'bg-accent/10 text-accent',
    checklist_updated: 'bg-accent/10 text-accent', report_generated: 'bg-risk-medium/10 text-risk-medium',
  }[type] || 'bg-black/4 text-text-secondary'
}

function formatDate(s) {
  if (!s) return ''
  return new Date(s).toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

onMounted(() => fetchLogs(1))
</script>
