import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../utils/api'
import { subscribeToReviewEvents } from '../utils/sse'

export const useReviewStore = defineStore('review', () => {
  const currentTask = ref(null)
  const results = ref([])
  const progress = ref({ completed: 0, total: 0 })
  const isRunning = ref(false)
  let sseConnection = null

  async function startReview(contractId) {
    currentTask.value = await api.createReviewTask(contractId)
    results.value = []
    progress.value = { completed: 0, total: 0 }
    isRunning.value = true

    sseConnection = subscribeToReviewEvents(currentTask.value.id, {
      onTaskStarted(data) {
        progress.value.total = data.total_clauses
      },
      onClauseStarted(_data) {
        // 条款开始审查
      },
      onClauseCompleted(data) {
        progress.value.completed = data.completed_clauses
        results.value.push(data.result)
      },
      onTaskCompleted(data) {
        isRunning.value = false
        currentTask.value = data.task
        results.value = data.results || results.value
      },
      onError() {
        isRunning.value = false
      },
    })
  }

  async function fetchResults(contractId) {
    results.value = await api.getReviewResults(contractId)
  }

  async function updateResult(resultId, data) {
    const updated = await api.updateReviewResult(resultId, data)
    const idx = results.value.findIndex(r => r.id === resultId)
    if (idx >= 0) results.value[idx] = updated
    return updated
  }

  function stopSSE() {
    if (sseConnection) { sseConnection.close(); sseConnection = null }
    isRunning.value = false
  }

  return { currentTask, results, progress, isRunning, startReview, fetchResults, updateResult, stopSSE }
})
