<template>
  <div>
    <h2 class="text-[24px] font-semibold text-text-primary mb-6">合同管理</h2>
    <SearchBar v-model="searchQuery" v-model:commodity-type="commodityFilter" />

    <!-- 加载中 -->
    <div v-if="store.loading" class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <SkeletonCard v-for="n in 4" :key="n" />
    </div>

    <!-- 错误 -->
    <EmptyState v-else-if="store.error" title="加载失败" :description="store.error">
      <template #action>
        <button @click="store.fetchList()" class="px-4 py-2 text-[14px] bg-accent text-white rounded-btn">重试</button>
      </template>
    </EmptyState>

    <!-- 搜索无结果 -->
    <EmptyState v-else-if="filteredList.length === 0 && searchQuery" title="没有匹配的合同" description="试试调整搜索条件" />

    <!-- 空列表 -->
    <EmptyState v-else-if="filteredList.length === 0" title="暂无合同" description="创建第一份合同开始审查">
      <template #action>
        <router-link v-if="isAdmin" to="/contracts/new" class="px-4 py-2 text-[14px] bg-accent text-white rounded-btn">新建合同</router-link>
        <button v-else disabled :title="'仅管理员可操作'" class="px-4 py-2 text-[14px] bg-accent text-white rounded-btn opacity-50 cursor-not-allowed">新建合同</button>
      </template>
    </EmptyState>

    <!-- 合同卡片网格 -->
    <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <ContractCard v-for="c in filteredList" :key="c.id" :contract="c" />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useContractsStore } from '../stores/contracts'
import { useUserStore } from '../stores/user'
import SearchBar from '../components/SearchBar.vue'
import ContractCard from '../components/ContractCard.vue'
import SkeletonCard from '../components/SkeletonCard.vue'
import EmptyState from '../components/EmptyState.vue'

const store = useContractsStore()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.currentUser.role === '管理员')
const searchQuery = ref('')
const commodityFilter = ref('')

const filteredList = computed(() => {
  let items = store.list
  if (commodityFilter.value) {
    items = items.filter(c => c.commodity_type === commodityFilter.value)
  }
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase()
    items = items.filter(c => c.title.toLowerCase().includes(q) || c.counterparty.toLowerCase().includes(q))
  }
  return items
})

onMounted(() => store.fetchList())
</script>
