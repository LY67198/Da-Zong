<template>
  <div class="space-y-1">
    <div
      v-for="(clause, idx) in clauses"
      :key="clause.id"
      @click="emit('select', clause)"
      :class="[
        'px-4 py-3 rounded-btn cursor-pointer transition-colors',
        selectedId === clause.id
          ? 'bg-accent/10 border border-accent/20'
          : 'hover:bg-black/3 border border-transparent'
      ]"
    >
      <div class="flex items-center gap-2 mb-1">
        <span class="text-[12px] font-numbers text-text-placeholder">#{{ idx + 1 }}</span>
        <span class="text-[12px] px-2 py-0.5 rounded-full bg-black/4 text-text-secondary">{{ clause.clause_type }}</span>
      </div>
      <p class="text-[13px] text-text-primary leading-relaxed line-clamp-2">
        {{ clause.text?.slice(0, 80) }}{{ clause.text?.length > 80 ? '...' : '' }}
      </p>
    </div>
  </div>
</template>

<script setup>
defineProps({ clauses: Array, selectedId: String })
const emit = defineEmits(['select'])
</script>
