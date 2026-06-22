<template>
  <aside class="w-[240px] min-h-[100dvh] bg-sidebar-bg border-r border-black/5 flex flex-col shrink-0">
    <!-- Logo -->
    <div class="px-6 pt-8 pb-6">
      <router-link to="/" class="block">
        <h1 class="text-lg font-semibold text-text-primary tracking-tight">合同风险审查</h1>
        <p class="text-[13px] text-text-placeholder mt-0.5">大宗商品交易</p>
      </router-link>
    </div>

    <!-- 导航 -->
    <nav class="flex-1 px-3 space-y-0.5">
      <router-link
        v-for="item in navItems"
        :key="item.to"
        :to="item.to"
        class="flex items-center gap-3 px-3 py-2.5 rounded-btn text-[14px] text-text-secondary hover:bg-black/5 transition-colors"
        active-class="!text-accent bg-accent/10 font-medium"
      >
        <component :is="item.icon" :size="20" />
        {{ item.label }}
      </router-link>
    </nav>

    <!-- 用户切换 -->
    <div class="px-4 py-4 border-t border-black/5">
      <select
        :value="userStore.currentUser.id"
        @change="onUserChange"
        class="w-full text-[13px] px-3 py-2 rounded-input border border-black/10 bg-white text-text-primary appearance-none cursor-pointer"
      >
        <option v-for="u in userStore.availableUsers" :key="u.id" :value="u.id">
          {{ u.name }} - {{ u.role }}
        </option>
      </select>
    </div>
  </aside>
</template>

<script setup>
import { useUserStore } from '../stores/user'
import { PhFiles, PhBookOpenText, PhChartBar, PhClipboardText } from '@phosphor-icons/vue'

const userStore = useUserStore()

const navItems = [
  { to: '/contracts', label: '合同管理', icon: PhFiles },
  { to: '/knowledge', label: '知识库', icon: PhBookOpenText },
  { to: '/reports', label: '报告中心', icon: PhChartBar },
  { to: '/audit-logs', label: '审计日志', icon: PhClipboardText },
]

function onUserChange(e) {
  const user = userStore.availableUsers.find(u => u.id === e.target.value)
  if (user) userStore.switchUser(user)
}
</script>
