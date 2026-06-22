<template>
  <div>
    <h2 class="text-[24px] font-semibold text-text-primary mb-6">报告中心</h2>

    <!-- 加载中 -->
    <div v-if="store.loading" class="grid grid-cols-4 gap-4 mb-6">
      <SkeletonCard v-for="n in 4" :key="n" />
    </div>

    <!-- 统计卡片 -->
    <div v-else class="grid grid-cols-4 gap-4 mb-6">
      <div class="glass-panel p-4 text-center">
        <div class="text-[28px] font-bold text-text-primary">{{ store.dashboard.stats.total }}</div>
        <div class="text-[12px] text-text-placeholder">总报告</div>
      </div>
      <div class="glass-panel p-4 text-center" style="background:#e8f5e9;">
        <div class="text-[28px] font-bold" style="color:#2e7d32;">{{ store.dashboard.stats.completed }}</div>
        <div class="text-[12px]" style="color:#666;">已完成</div>
      </div>
      <div class="glass-panel p-4 text-center" style="background:#fff3e0;">
        <div class="text-[28px] font-bold" style="color:#ef6c00;">{{ store.dashboard.stats.processing }}</div>
        <div class="text-[12px]" style="color:#666;">处理中</div>
      </div>
      <div class="glass-panel p-4 text-center" style="background:#ffebee;">
        <div class="text-[28px] font-bold" style="color:#c62828;">{{ store.dashboard.stats.failed }}</div>
        <div class="text-[12px]" style="color:#666;">失败</div>
      </div>
    </div>

    <!-- 筛选栏 -->
    <div class="flex items-center gap-3 mb-4">
      <select
        v-model="statusFilter"
        @change="fetchData"
        class="text-[13px] px-3 py-2 rounded-input border border-black/10 bg-white text-text-primary"
      >
        <option value="">全部状态</option>
        <option value="已完成">已完成</option>
        <option value="处理中">处理中</option>
        <option value="失败">失败</option>
      </select>
      <select
        v-model="contractFilter"
        @change="fetchData"
        class="text-[13px] px-3 py-2 rounded-input border border-black/10 bg-white text-text-primary"
      >
        <option value="">全部合同</option>
        <option v-for="c in contracts" :key="c.id" :value="c.id">{{ c.id }} {{ c.title }}</option>
      </select>
    </div>

    <!-- 空态 -->
    <EmptyState v-if="store.dashboard.items.length === 0 && !store.loading" title="暂无报告" description="合同详情页中生成的报告将在此汇总展示" />

    <!-- 报告列表 -->
    <div v-else class="glass-panel overflow-hidden">
      <div class="grid grid-cols-[1fr_2fr_80px_80px_120px_80px] gap-3 px-5 py-3 bg-black/2 text-[12px] text-text-placeholder font-medium border-b border-black/5">
        <span>报告 ID</span>
        <span>合同</span>
        <span>格式</span>
        <span>状态</span>
        <span>时间</span>
        <span>操作</span>
      </div>
      <div
        v-for="r in store.dashboard.items"
        :key="r.id"
        class="grid grid-cols-[1fr_2fr_80px_80px_120px_80px] gap-3 px-5 py-3.5 border-b border-black/5 last:border-b-0 text-[13px] items-center"
      >
        <span class="font-mono text-[12px] text-text-secondary">{{ r.id }}</span>
        <router-link :to="`/contracts/${r.contract_id}`" class="text-accent-link hover:underline truncate">
          {{ r.contract_title }}
        </router-link>
        <span>
          <span :class="r.format === 'md' ? 'bg-accent/10 text-accent' : 'bg-risk-medium/10 text-risk-medium'" class="text-[11px] px-2 py-0.5 rounded-full font-medium">
            {{ r.format === 'md' ? 'MD' : 'DOCX' }}
          </span>
        </span>
        <span :class="statusClass(r.status)" class="text-[12px]">{{ r.status }}</span>
        <span class="text-[12px] text-text-placeholder">{{ formatDate(r.created_at) }}</span>
        <span>
          <a
            v-if="r.status === '已完成'"
            :href="store.downloadUrl(r.id)"
            class="text-[12px] text-accent-link hover:underline"
          >
            下载
          </a>
          <span v-else class="text-[12px] text-text-placeholder">—</span>
        </span>
      </div>
    </div>

    <Toast :message="toastMsg" :type="toastType" :show="toastShow" @close="toastShow = false" />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useReportsStore } from '../stores/reports'
import { useContractsStore } from '../stores/contracts'
import SkeletonCard from '../components/SkeletonCard.vue'
import EmptyState from '../components/EmptyState.vue'
import Toast from '../components/Toast.vue'

const store = useReportsStore()
const contractsStore = useContractsStore()
const statusFilter = ref('')
const contractFilter = ref('')
const contracts = ref([])

const toastMsg = ref('')
const toastType = ref('info')
const toastShow = ref(false)

function statusClass(status) {
  if (status === '已完成') return 'text-risk-low'
  if (status === '处理中') return 'text-risk-medium'
  if (status === '失败') return 'text-risk-high'
  return 'text-text-placeholder'
}

function formatDate(s) {
  if (!s) return ''
  return new Date(s).toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
}

async function fetchData() {
  const params = {}
  if (statusFilter.value) params.status = statusFilter.value
  if (contractFilter.value) params.contract_id = contractFilter.value
  await store.fetchAllReports(params)
}

onMounted(async () => {
  await contractsStore.fetchList()
  contracts.value = contractsStore.list
  await fetchData()
})
</script>
