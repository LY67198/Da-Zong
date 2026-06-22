<template>
  <div class="glass-panel p-5 flex items-center justify-between">
    <div class="flex items-center gap-4">
      <div :class="['w-10 h-10 rounded-btn flex items-center justify-center', formatClass]">
        <PhFileText v-if="report.format === 'md'" :size="20" />
        <PhFileDoc v-else :size="20" />
      </div>
      <div>
        <p class="text-[14px] font-medium text-text-primary">
          {{ report.format === 'md' ? 'Markdown 报告' : 'Word 报告' }}
        </p>
        <p class="text-[12px] text-text-placeholder">{{ formatDate(report.created_at) }}</p>
      </div>
    </div>
    <div class="flex items-center gap-3">
      <span :class="['text-[12px] px-2 py-0.5 rounded-full font-medium', statusClass]">
        {{ statusLabel }}
      </span>
      <a
        v-if="report.status === '已完成'"
        :href="downloadUrl"
        class="text-[13px] text-accent-link hover:underline flex items-center gap-1"
      >
        <PhDownload :size="14" /> 下载
      </a>
      <span v-else-if="report.status === '处理中'" class="text-[13px] text-text-placeholder">
        处理中...
      </span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { PhFileText, PhFileDoc, PhDownload } from '@phosphor-icons/vue'
import { useReportsStore } from '../stores/reports'

const props = defineProps({ report: Object })
const store = useReportsStore()

const formatClass = computed(() =>
  props.report.format === 'md' ? 'bg-accent/10 text-accent' : 'bg-risk-medium/10 text-risk-medium'
)

const statusLabel = { '处理中': '处理中', '已完成': '已完成', '失败': '失败' }[props.report.status] || props.report.status

const statusClass = {
  '处理中': 'bg-risk-medium/10 text-risk-medium',
  '已完成': 'bg-risk-low/10 text-risk-low',
  '失败': 'bg-risk-high/10 text-risk-high',
}[props.report.status] || 'bg-black/4 text-text-secondary'

const downloadUrl = computed(() => store.downloadUrl(props.report.id))

function formatDate(s) {
  if (!s) return ''
  return new Date(s).toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}
</script>
