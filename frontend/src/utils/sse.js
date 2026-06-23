/**
 * 连接到审查任务 SSE 流。
 *
 * @param {string} taskId - 审查任务 ID
 * @param {object} callbacks - 事件回调
 * @param {function} callbacks.onStateSync - 连接后首次状态同步
 * @param {function} callbacks.onTaskStarted
 * @param {function} callbacks.onClauseStarted
 * @param {function} callbacks.onClauseCompleted
 * @param {function} callbacks.onTaskCompleted
 * @param {function} callbacks.onError
 * @returns {{ close: function }}
 */
export function subscribeToReviewEvents(taskId, callbacks) {
  const url = `/api/review-tasks/${taskId}/events`
  const es = new EventSource(url)

  es.addEventListener('state_sync', (e) => {
    callbacks.onStateSync?.(JSON.parse(e.data))
  })
  es.addEventListener('task_started', (e) => {
    callbacks.onTaskStarted?.(JSON.parse(e.data))
  })
  es.addEventListener('clause_started', (e) => {
    callbacks.onClauseStarted?.(JSON.parse(e.data))
  })
  es.addEventListener('clause_completed', (e) => {
    callbacks.onClauseCompleted?.(JSON.parse(e.data))
  })
  es.addEventListener('progress_update', (e) => {
    callbacks.onProgressUpdate?.(JSON.parse(e.data))
  })
  es.addEventListener('task_completed', (e) => {
    callbacks.onTaskCompleted?.(JSON.parse(e.data))
    es.close()
  })
  es.onerror = (e) => {
    callbacks.onError?.(e.type)
    // 不主动 close，让浏览器重连或由 store 控制生命周期
  }

  return {
    close: () => es.close(),
  }
}
