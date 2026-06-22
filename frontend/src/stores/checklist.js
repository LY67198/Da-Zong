import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../utils/api'

export const useChecklistStore = defineStore('checklist', () => {
  const items = ref({ legal: [], procurement: [], finance: [] })
  const loading = ref(false)

  async function fetch(contractId) {
    loading.value = true
    try {
      items.value = await api.getChecklists(contractId)
    } finally {
      loading.value = false
    }
  }

  async function updateItem(itemId, data) {
    const updated = await api.updateChecklistItem(itemId, data)
    for (const role of ['legal', 'procurement', 'finance']) {
      const idx = items.value[role]?.findIndex(i => i.id === itemId) ?? -1
      if (idx >= 0) { items.value[role][idx] = updated; break }
    }
    return updated
  }

  return { items, loading, fetch, updateItem }
})
