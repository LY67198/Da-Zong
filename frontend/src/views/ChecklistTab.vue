<template>
  <div>
    <RoleTabNav v-model="activeRole" @select="activeRole = $event" />

    <div v-if="store.loading" class="py-10">
      <SkeletonTable :rows="4" :cols="3" />
    </div>

    <EmptyState v-else-if="!currentItems.length" title="暂无清单项" description="请先完成合同审查以生成角色清单" />

    <div v-else class="glass-panel p-6">
      <div class="flex items-center gap-4 text-[12px] font-medium text-text-placeholder uppercase tracking-wide pb-3 border-b border-black/5 mb-1">
        <span class="flex-1">审查项</span>
        <span class="w-12 shrink-0">风险</span>
        <span class="w-16 shrink-0">状态</span>
        <span class="w-14 shrink-0" />
      </div>
      <ChecklistRow v-for="item in currentItems" :key="item.id" :item="item" />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useChecklistStore } from '../stores/checklist'
import { useUserStore } from '../stores/user'
import RoleTabNav from '../components/RoleTabNav.vue'
import ChecklistRow from '../components/ChecklistRow.vue'
import SkeletonTable from '../components/SkeletonTable.vue'
import EmptyState from '../components/EmptyState.vue'

const props = defineProps({ contractId: String })
const store = useChecklistStore()
const userStore = useUserStore()
const activeRole = ref(userStore.currentRoleKey)

const currentItems = computed(() => store.items[activeRole.value] || [])

// 侧边栏切换角色 → 自动切换清单 Tab
watch(() => userStore.currentRoleKey, (key) => { activeRole.value = key })

onMounted(() => store.fetch(props.contractId))
watch(() => props.contractId, (id) => { activeRole.value = userStore.currentRoleKey; store.fetch(id) })
</script>
