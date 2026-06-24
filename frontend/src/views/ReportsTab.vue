<template>
  <div>
    <div class="flex items-center gap-3 mb-4">
      <button
        @click="generateReport('md')"
        :disabled="generating || !isAdmin"
        :title="!isAdmin ? '仅管理员可操作' : ''"
        class="px-4 py-2 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors disabled:opacity-50 flex items-center gap-2"
      >
        <PhFileText :size="16" />
        {{ generating ? '生成中...' : '生成 Markdown 报告' }}
      </button>
      <button
        @click="generateReport('docx')"
        :disabled="generating || !isAdmin"
        :title="!isAdmin ? '仅管理员可操作' : ''"
        class="px-4 py-2 text-[14px] font-medium border border-accent text-accent rounded-btn hover:bg-accent/5 transition-colors disabled:opacity-50 flex items-center gap-2"
      >
        <PhFileDoc :size="16" />
        生成 Word 报告
      </button>
    </div>

    <div v-if="store.loading" class="space-y-3">
      <SkeletonCard v-for="n in 2" :key="n" />
    </div>

    <EmptyState v-else-if="reports.length === 0" title="暂无报告" description="点击上方按钮生成审查报告" />

    <div v-else class="space-y-3">
      <ReportCard v-for="r in reports" :key="r.id" :report="r" />
    </div>

    <Toast :message="toastMsg" :type="toastType" :show="toastShow" @close="toastShow = false" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useReportsStore } from '../stores/reports'
import { useUserStore } from '../stores/user'
import ReportCard from '../components/ReportCard.vue'
import SkeletonCard from '../components/SkeletonCard.vue'
import EmptyState from '../components/EmptyState.vue'
import Toast from '../components/Toast.vue'
import { PhFileText, PhFileDoc } from '@phosphor-icons/vue'

const props = defineProps({ contractId: String })
const store = useReportsStore()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.currentUser.role === '管理员')
const generating = ref(false)
const toastMsg = ref('')
const toastType = ref('info')
const toastShow = ref(false)

const reports = computed(() => store.list)

onMounted(() => store.fetchContractReports(props.contractId))
watch(() => props.contractId, (id) => store.fetchContractReports(id))

async function generateReport(format) {
  generating.value = true
  try {
    await store.createReport(props.contractId, format, userStore.currentUser.id)
    toastMsg.value = '报告生成任务已创建，稍后刷新查看'
    toastType.value = 'info'
    toastShow.value = true
    setTimeout(() => store.fetchContractReports(props.contractId), 2000)
  } catch (e) {
    toastMsg.value = e.message || '创建失败'
    toastType.value = 'error'
    toastShow.value = true
  } finally {
    generating.value = false
  }
}
</script>
