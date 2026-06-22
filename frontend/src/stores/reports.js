import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../utils/api'

export const useReportsStore = defineStore('reports', () => {
  const list = ref([])
  const dashboard = ref({ stats: { total: 0, completed: 0, processing: 0, failed: 0 }, items: [] })
  const loading = ref(false)

  async function fetchContractReports(contractId) {
    loading.value = true
    try { list.value = await api.getContractReports(contractId) }
    finally { loading.value = false }
  }

  async function createReport(contractId, format, generatedBy) {
    return await api.createReport(contractId, format, generatedBy)
  }

  async function checkStatus(id) {
    return await api.getReportStatus(id)
  }

  function downloadUrl(id) {
    return api.getReportDownloadUrl(id)
  }

  async function fetchAllReports(params = {}) {
    loading.value = true
    try { dashboard.value = await api.getAllReports(params) }
    finally { loading.value = false }
  }

  return { list, dashboard, loading, fetchContractReports, createReport, checkStatus, downloadUrl, fetchAllReports }
})
