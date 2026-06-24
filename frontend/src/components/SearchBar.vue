<template>
  <div class="flex items-center gap-3 mb-6">
    <div class="relative flex-1">
      <PhMagnifyingGlass :size="18" class="absolute left-3 top-1/2 -translate-y-1/2 text-text-placeholder" />
      <input
        :value="modelValue"
        @input="$emit('update:modelValue', $event.target.value)"
        placeholder="搜索合同..."
        class="w-full pl-9 pr-4 py-2.5 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-2 focus:ring-accent/40 transition-shadow"
      />
    </div>
    <select
      :value="commodityType"
      @change="$emit('update:commodityType', $event.target.value)"
      class="px-3 py-2.5 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-secondary"
    >
      <option value="">全部品类</option>
      <option value="煤炭">煤炭</option>
      <option value="钢材">钢材</option>
      <option value="有色金属">有色金属</option>
      <option value="化工品">化工品</option>
      <option value="其他">其他</option>
    </select>
    <router-link
      v-if="isAdmin"
      to="/contracts/new"
      class="shrink-0 px-4 py-2.5 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors"
    >
      新建合同
    </router-link>
    <button
      v-else
      disabled
      title="仅管理员可操作"
      class="shrink-0 px-4 py-2.5 text-[14px] font-medium bg-accent text-white rounded-btn opacity-50 cursor-not-allowed"
    >
      新建合同
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useUserStore } from '../stores/user'
import { PhMagnifyingGlass } from '@phosphor-icons/vue'

defineProps({
  modelValue: String,
  commodityType: String,
})
defineEmits(['update:modelValue', 'update:commodityType'])

const userStore = useUserStore()
const isAdmin = computed(() => userStore.currentUser.role === '管理员')
</script>
