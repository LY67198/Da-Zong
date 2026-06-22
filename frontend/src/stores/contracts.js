import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../utils/api'

export const useContractsStore = defineStore('contracts', () => {
  const list = ref([])
  const current = ref(null)
  const clauses = ref([])
  const loading = ref(false)
  const error = ref(null)

  async function fetchList() {
    loading.value = true
    error.value = null
    try {
      list.value = await api.getContracts()
    } catch (e) {
      error.value = e.message
    } finally {
      loading.value = false
    }
  }

  async function fetchOne(id) {
    loading.value = true
    try {
      current.value = await api.getContract(id)
    } catch (e) {
      error.value = e.message
    } finally {
      loading.value = false
    }
  }

  async function create(data) {
    const c = await api.createContract(data)
    list.value.unshift(c)
    return c
  }

  async function setText(id, text) {
    const c = await api.setContractText(id, text)
    current.value = c
    return c
  }

  async function uploadFile(id, file) {
    const c = await api.uploadContractFile(id, file)
    current.value = c
    return c
  }

  async function deleteContract(id) {
    await api.deleteContract(id)
    list.value = list.value.filter(c => c.id !== id)
  }

  async function fetchClauses(id) {
    clauses.value = await api.getClauses(id)
  }

  return { list, current, clauses, loading, error, fetchList, fetchOne, create, setText, uploadFile, fetchClauses, deleteContract }
})
