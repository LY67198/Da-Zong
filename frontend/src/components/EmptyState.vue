<template>
  <div class="flex flex-col items-center justify-center py-20 text-center">
    <slot name="icon">
      <div class="w-16 h-16 rounded-full bg-black/3 flex items-center justify-center mb-4">
        <PhFiles :size="28" class="text-text-placeholder" />
      </div>
    </slot>
    <p class="text-text-secondary text-[15px] mb-1">{{ title }}</p>
    <p v-if="description" class="text-text-placeholder text-[13px] mb-6">{{ description }}</p>
    <slot name="action" />
  </div>
</template>

<script setup>
import { PhFiles } from '@phosphor-icons/vue'
defineProps({ title: String, description: String })
</script>
