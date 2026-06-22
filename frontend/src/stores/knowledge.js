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
    return await api.uploadKnowledgeFile(docId, file)
  }

  async function indexDoc(docId) {
    return await api.indexDocument(docId)
  }

  return { docs, loading, fetchAll, create, uploadFile, indexDoc }
})
