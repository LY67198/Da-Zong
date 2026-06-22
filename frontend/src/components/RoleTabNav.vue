<template>
  <div class="flex items-center gap-2 mb-4">
    <button
      v-for="role in roles"
      :key="role.key"
      @click="emit('select', role.key)"
      :class="[
        'px-4 py-2 text-[14px] font-medium rounded-btn transition-colors',
        modelValue === role.key
          ? 'bg-accent text-white'
          : 'text-text-secondary bg-black/3 hover:bg-black/5'
      ]"
    >
      {{ role.label }}
    </button>
  </div>
</template>

<script setup>
defineProps({ modelValue: String })
const emit = defineEmits(['select'])
const roles = [
  { key: 'legal', label: '法务' },
  { key: 'procurement', label: '采购' },
  { key: 'finance', label: '财务' },
]
</script>
