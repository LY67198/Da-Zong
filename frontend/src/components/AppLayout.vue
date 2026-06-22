<template>
  <div class="flex min-h-[100dvh]">
    <Sidebar />
    <main class="flex-1 overflow-auto">
      <div class="max-w-[1200px] mx-auto py-8 px-10">
        <slot />
      </div>
    </main>
  </div>
</template>

<script setup>
import Sidebar from './Sidebar.vue'
</script>
