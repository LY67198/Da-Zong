<template>
  <Teleport to="body">
    <Transition name="toast">
      <div v-if="visible" :class="[
        'fixed top-6 right-6 z-50 px-5 py-3 rounded-card glass-panel text-[14px] max-w-[360px]',
        type === 'error' ? 'text-risk-high' : type === 'success' ? 'text-risk-low' : 'text-text-primary'
      ]">
        {{ message }}
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  message: String,
  type: { type: String, default: 'info' },
  show: Boolean,
  duration: { type: Number, default: 3000 },
})

const emit = defineEmits(['close'])
const visible = ref(false)
let timer = null

watch(() => props.show, (val) => {
  if (val) {
    visible.value = true
    clearTimeout(timer)
    timer = setTimeout(() => { visible.value = false; emit('close') }, props.duration)
  }
})
</script>

<style scoped>
.toast-enter-active { transition: all 0.3s ease; }
.toast-leave-active { transition: all 0.2s ease; }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translateY(-8px); }
</style>
