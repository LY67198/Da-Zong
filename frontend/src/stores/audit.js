import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../utils/api'

export const useAuditStore = defineStore('audit', () => {
  const logs = ref([])
  const total = ref(0)
  const loading = ref(false)

  async function fetch(params = {}) {
    loading.value = true
    try {
      const data = await api.getAuditLogs(params)
      logs.value = data.items || data
      total.value = data.total || logs.value.length
    } finally {
      loading.value = false
    }
  }

  return { logs, total, loading, fetch }
})
