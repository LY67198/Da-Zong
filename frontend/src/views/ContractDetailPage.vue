<template>
  <div>
    <ContractInfoBar :contract="store.current" />

    <!-- 加载中 -->
    <div v-if="store.loading && !store.current" class="py-20">
      <SkeletonCard />
    </div>

    <!-- 404 -->
    <EmptyState v-else-if="store.error && !store.current" title="合同不存在" description="请检查链接或返回列表" />

    <!-- 内容 -->
    <template v-else-if="store.current">
      <!-- Tab 导航 -->
      <div class="flex items-center gap-0 border-b border-black/5 mb-6">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          @click="activeTab = tab.key"
          :class="[
            'px-5 py-3 text-[14px] font-medium relative transition-colors',
            activeTab === tab.key ? 'text-accent' : 'text-text-secondary hover:text-text-primary'
          ]"
        >
          {{ tab.label }}
          <span
            v-if="activeTab === tab.key"
            class="absolute bottom-0 left-0 right-0 h-0.5 bg-accent rounded-full"
          />
        </button>

        <!-- 文本录入按钮 -->
        <div class="ml-auto flex items-center gap-2">
          <button
            v-if="store.current.status === '待解析'"
            @click="showTextInput = !showTextInput"
            class="text-[13px] text-accent hover:text-accent-hover transition-colors"
          >
            录入合同文本
          </button>
        </div>
      </div>

      <!-- 文本录入区 -->
      <div v-if="showTextInput" class="glass-panel p-6 mb-6">
        <textarea
          v-model="textInput"
          rows="6"
          placeholder="粘贴合同全文..."
          class="w-full px-4 py-3 text-[13px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-2 focus:ring-accent/40 resize-y mb-3"
        />
        <div class="flex items-center gap-3">
          <button
            @click="handleSetText"
            :disabled="!textInput.trim() || settingText"
            class="px-4 py-2 text-[13px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover disabled:opacity-50"
          >
            {{ settingText ? '处理中...' : '提交文本' }}
          </button>
          <label class="px-4 py-2 text-[13px] text-text-secondary rounded-btn border border-black/10 hover:bg-black/3 cursor-pointer transition-colors">
            上传文件
            <input type="file" accept=".txt,.docx,.pdf" class="hidden" @change="handleFileUpload" />
          </label>
        </div>
      </div>

      <!-- Tab 内容 -->
      <ClausesTab v-if="activeTab === 'clauses'" :contract-id="store.current.id" />
      <ReviewTab v-else-if="activeTab === 'review'" :contract-id="store.current.id" />
      <ChecklistTab v-else-if="activeTab === 'checklist'" :contract-id="store.current.id" />
      <ReportsTab v-else-if="activeTab === 'reports'" :contract-id="store.current.id" />
    </template>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useContractsStore } from '../stores/contracts'
import ContractInfoBar from '../components/ContractInfoBar.vue'
import EmptyState from '../components/EmptyState.vue'
import SkeletonCard from '../components/SkeletonCard.vue'
import ClausesTab from './ClausesTab.vue'
import ReviewTab from './ReviewTab.vue'
import ChecklistTab from './ChecklistTab.vue'
import ReportsTab from './ReportsTab.vue'

const route = useRoute()
const store = useContractsStore()

const activeTab = ref('clauses')
const showTextInput = ref(false)
const textInput = ref('')
const settingText = ref(false)

const tabs = [
  { key: 'clauses', label: '条款' },
  { key: 'review', label: '审查结果' },
  { key: 'checklist', label: '角色清单' },
  { key: 'reports', label: '报告' },
]

onMounted(async () => {
  await store.fetchOne(route.params.id)
  if (store.current?.status !== '待解析') {
    showTextInput.value = false
  } else {
    showTextInput.value = true
  }
})

async function handleSetText() {
  settingText.value = true
  try {
    await store.setText(store.current.id, textInput.value)
    showTextInput.value = false
  } finally {
    settingText.value = false
  }
}

async function handleFileUpload(e) {
  const file = e.target.files[0]
  if (!file) return
  settingText.value = true
  try {
    await store.uploadFile(store.current.id, file)
    showTextInput.value = false
  } finally {
    settingText.value = false
  }
}
</script>
