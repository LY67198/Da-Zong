import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../utils/api'
import { subscribeToReviewEvents } from '../utils/sse'

export const useReviewStore = defineStore('review', () => {
  const currentTask = ref(null)
  const results = ref([])
  const progress = ref({ completed: 0, total: 0 })
  const isRunning = ref(false)
  const statusMessage = ref('')
  let sseConnection = null
  let contractId = null

  // ── 共享 SSE 回调（startReview / resumeIfRunning 共用）──
  function _createSSECallbacks(taskId) {
    return {
      onStateSync(data) {
        progress.value = {
          completed: data.completed_clauses,
          total: data.total_clauses,
        }
        if (data.results && data.results.length > 0) {
          results.value = data.results.map(r => ({
            ...r,
            need_human_review: r.risk_level === '高' || r.risk_level === '中',
          }))
        }
        if (data.status === '已完成') {
          isRunning.value = false
          statusMessage.value = `审查完成 — ${data.high_risk_count} 高风险, ${data.medium_risk_count} 中风险, ${data.low_risk_count} 低风险`
        } else if (data.status === '审查失败') {
          isRunning.value = false
          statusMessage.value = '审查任务失败'
        } else {
          statusMessage.value = `审查中 ${data.completed_clauses} / ${data.total_clauses} — ${data.high_risk_count} 高风险, ${data.medium_risk_count} 中风险`
        }
      },
      onTaskStarted(data) {
        progress.value.total = data.total_clauses
        statusMessage.value = `正在审查 0 / ${data.total_clauses} 条款`
      },
      onClauseStarted(data) {
        statusMessage.value = `正在审查第 ${data.clause_no} 条 — ${data.clause_type}`
      },
      onClauseCompleted(data) {
        statusMessage.value = `已完成 ${progress.value.completed} / ${progress.value.total} 条款`
        const exists = results.value.find(r => r.id === data.review_result_id)
        if (!exists) {
          results.value.push({
            id: data.review_result_id,
            clause_id: data.clause_id,
            risk_level: data.risk_level,
            risk_type: data.risk_type,
            issue_summary: data.issue_summary,
            suggestion: data.suggestion,
            suggested_text: data.suggested_text || '',
            compliance_basis: data.compliance_basis || [],
            role_checklist: data.role_checklist || {},
            need_human_review: data.risk_level === '高' || data.risk_level === '中',
            human_status: null,
          })
        }
      },
      onTaskCompleted(data) {
        isRunning.value = false
        statusMessage.value = '审查完成，正在加载结果...'
        currentTask.value = { ...currentTask.value, ...data }
        fetchResults(data.contract_id || contractId).then(() => {
          statusMessage.value = `审查完成 — ${data.high_risk_count} 高风险, ${data.medium_risk_count} 中风险, ${data.low_risk_count} 低风险`
        })
      },
      onProgressUpdate(data) {
        progress.value = { completed: data.completed, total: data.total }
        statusMessage.value = `审查中 ${data.completed} / ${data.total} — ${data.high} 高风险, ${data.medium} 中风险`
      },
      onError(err) {
        statusMessage.value = `连接中断: ${err || '未知错误'}`
      },
    }
  }

  async function startReview(cid) {
    contractId = cid
    try {
      currentTask.value = await api.ensureReviewTask(contractId)
    } catch {
      try {
        currentTask.value = await api.createReviewTask(contractId)
      } catch (e) {
        if (e.status === 409) {
          statusMessage.value = '该合同已有审查任务在进行中'
          isRunning.value = false
          return
        }
        throw e
      }
    }
    results.value = []
    progress.value = { completed: 0, total: 0 }
    statusMessage.value = '正在连接...'
    isRunning.value = true

    sseConnection = subscribeToReviewEvents(currentTask.value.id, _createSSECallbacks())
  }

  // ── 页面切换回来后恢复 SSE 连接 ──
  async function resumeIfRunning(cid) {
    // 先关闭旧连接（如果有）
    if (sseConnection) { sseConnection.close(); sseConnection = null }
    contractId = cid
    try {
      const task = await api.ensureReviewTask(cid)
      currentTask.value = task
      // 先拉取最新已持久化的结果
      await fetchResults(cid)
      if (task.status === '审查中' || task.status === '待处理') {
        isRunning.value = true
        progress.value = {
          completed: task.completed_clauses || 0,
          total: task.total_clauses || 0,
        }
        statusMessage.value = `审查中 ${progress.value.completed} / ${progress.value.total} — ${task.high_risk_count || 0} 高风险, ${task.medium_risk_count || 0} 中风险`
        sseConnection = subscribeToReviewEvents(task.id, _createSSECallbacks())
      } else if (task.status === '已完成') {
        isRunning.value = false
        progress.value = { completed: task.total_clauses, total: task.total_clauses }
        statusMessage.value = `审查完成 — ${task.high_risk_count} 高风险, ${task.medium_risk_count} 中风险, ${task.low_risk_count} 低风险`
      } else {
        // 失败等其他状态：只展示已持久化结果
        isRunning.value = false
      }
    } catch {
      // 无活跃任务，只拉取已有结果
      await fetchResults(cid)
    }
  }

  async function fetchResults(cid) {
    try {
      const data = await api.getReviewResults(cid || contractId)
      results.value = data
      if (data.length === 0) {
        currentTask.value = null
        progress.value = { completed: 0, total: 0 }
        statusMessage.value = ''
        isRunning.value = false
        contractId = null
      }
    } catch {
      // keep existing partial results
    }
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

  return { currentTask, results, progress, isRunning, statusMessage, startReview, resumeIfRunning, fetchResults, updateResult, stopSSE }
})
