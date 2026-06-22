import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../utils/api'

export const useReportsStore = defineStore('reports', () => {
  const list = ref([])
  const loading = ref(false)

  async function fetchContractReports(contractId) {
    loading.value = true
    try { list.value = await api.getContractReports(contractId) }
    finally { loading.value = false }
  }

  async function createReport(contractId, format) {
    return await api.createReport(contractId, format)
  }

  async function checkStatus(id) {
    return await api.getReportStatus(id)
  }

  function downloadUrl(id) {
    return api.getReportDownloadUrl(id)
  }

  return { list, loading, fetchContractReports, createReport, checkStatus, downloadUrl }
})
