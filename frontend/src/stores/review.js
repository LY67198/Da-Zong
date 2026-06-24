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

  async function startReview(cid) {
    contractId = cid
    // 使用 ensure 端点：如果已有活跃任务则复用，否则创建新任务
    try {
      currentTask.value = await api.ensureReviewTask(contractId)
    } catch {
      // ensure 端点不可用时回退到普通创建
      try {
        currentTask.value = await api.createReviewTask(contractId)
      } catch (e) {
        // 409 表示已有活跃任务，尝试从现有状态恢复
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

    sseConnection = subscribeToReviewEvents(currentTask.value.id, {
      onStateSync(data) {
        // 服务器发送的完整状态同步（首次连接或重连时）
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
        // data = { clause_id, clause_no, review_result_id, risk_level, risk_type, issue_summary, suggestion, compliance_basis }
        statusMessage.value = `已完成 ${progress.value.completed} / ${progress.value.total} 条款`
        // 避免 state_sync 已加载的数据被重复追加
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
            need_human_review: data.risk_level === '高' || data.risk_level === '中',
            human_status: null,
          })
        }
      },
      onTaskCompleted(data) {
        isRunning.value = false
        statusMessage.value = '审查完成，正在加载结果...'
        // data = { task_id, contract_id, high_risk_count, medium_risk_count, low_risk_count }
        currentTask.value = { ...currentTask.value, ...data }
        // 拉取完整审查结果替换 SSE 轻量数据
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
        // 不再把 isRunning 设为 false，让 EventSource 自动重连
      },
    })
  }

  async function fetchResults(cid) {
    try {
      const data = await api.getReviewResults(cid || contractId)
      results.value = data
      // 无审查数据时重置 store，避免残留上一个合同的状态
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

  return { currentTask, results, progress, isRunning, statusMessage, startReview, fetchResults, updateResult, stopSSE }
})
