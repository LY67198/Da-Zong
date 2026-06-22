<template>
  <div class="animate-pulse">
    <div v-for="i in rows" :key="i" class="flex gap-6 py-3.5 border-b border-black/5">
      <div v-for="j in cols" :key="j" class="h-4 bg-black/5 rounded" :style="{ width: `${80 + (j * 30) % 100}px` }" />
    </div>
  </div>
</template>

<script setup>
defineProps({ rows: { type: Number, default: 5 }, cols: { type: Number, default: 4 } })
</script>
