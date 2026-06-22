<template>
  <div class="flex flex-col items-center justify-center py-32 text-center">
    <p class="text-[64px] font-semibold text-text-placeholder mb-4">404</p>
    <p class="text-[16px] text-text-secondary mb-6">页面不存在</p>
    <router-link
      to="/contracts"
      class="px-5 py-2.5 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors"
    >
      返回首页
    </router-link>
  </div>
</template>
