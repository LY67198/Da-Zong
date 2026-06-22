<template>
  <div v-if="store.clauses.length === 0 && clausesLoading" class="py-10">
    <SkeletonCard v-for="n in 3" :key="n" class="mb-3" />
  </div>

  <EmptyState v-else-if="store.clauses.length === 0" title="暂无条款" description="请先录入合同文本进行条款拆分" />

  <div v-else class="flex gap-6">
    <!-- 左栏: 条款列表 -->
    <div class="w-[38%] shrink-0 max-h-[calc(100dvh-280px)] overflow-y-auto pr-2">
      <ClauseList :clauses="store.clauses" :selected-id="selected?.id" @select="selectClause" />
    </div>

    <!-- 右栏: 条款详情 -->
    <div class="flex-1">
      <div v-if="!selected" class="glass-panel p-10 text-center">
        <p class="text-text-placeholder text-[14px]">选择左侧条款查看详情</p>
      </div>
      <div v-else class="glass-panel p-6">
        <div class="flex items-center gap-2 mb-4">
          <span class="text-[13px] font-numbers text-text-placeholder">条款 #{{ selectedIndex + 1 }}</span>
          <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ selected.clause_type }}</span>
        </div>
        <p class="text-[15px] text-text-primary leading-relaxed whitespace-pre-wrap">{{ selected.text }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useContractsStore } from '../stores/contracts'
import ClauseList from '../components/ClauseList.vue'
import SkeletonCard from '../components/SkeletonCard.vue'
import EmptyState from '../components/EmptyState.vue'

const props = defineProps({ contractId: String })
const store = useContractsStore()
const selected = ref(null)
const clausesLoading = ref(false)

const selectedIndex = computed(() => store.clauses.findIndex(c => c.id === selected.value?.id))

onMounted(() => {
  clausesLoading.value = true
  store.fetchClauses(props.contractId).finally(() => { clausesLoading.value = false })
})

watch(() => props.contractId, (id) => {
  clausesLoading.value = true
  store.fetchClauses(id).finally(() => { clausesLoading.value = false })
})

function selectClause(clause) {
  selected.value = clause
}
</script>
