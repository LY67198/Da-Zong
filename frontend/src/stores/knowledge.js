import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../utils/api'

export const useKnowledgeStore = defineStore('knowledge', () => {
  const docs = ref([])
  const loading = ref(false)

  async function fetchAll() {
    loading.value = true
    try { docs.value = await api.getKnowledgeDocs() }
    finally { loading.value = false }
  }

  async function create(data) {
    const doc = await api.createKnowledgeDoc(data)
    docs.value.unshift(doc)
    return doc
  }

  async function uploadFile(docId, file) {
    const updated = await api.uploadKnowledgeFile(docId, file)
    // 更新本地列表中的文档
    const idx = docs.value.findIndex(d => d.id === docId)
    if (idx !== -1) docs.value[idx] = updated
    return updated
  }

  async function indexDoc(docId) {
    const updated = await api.indexDocument(docId)
    const idx = docs.value.findIndex(d => d.id === docId)
    if (idx !== -1) docs.value[idx] = updated
    return updated
  }

  async function fetchContent(docId) {
    return await api.getKnowledgeContent(docId)
  }

  async function remove(docId) {
    await api.deleteKnowledgeDoc(docId)
    docs.value = docs.value.filter(d => d.id !== docId)
  }

  return { docs, loading, fetchAll, create, uploadFile, indexDoc, fetchContent, remove }
})
