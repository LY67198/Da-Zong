const BASE = '/api'

async function request(url, options = {}) {
  const res = await fetch(`${BASE}${url}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }))
    throw new Error(body.detail || `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  // ── 合同 ──
  getContracts: () => request('/contracts'),
  getContract: (id) => request(`/contracts/${id}`),
  createContract: (data) => request('/contracts', { method: 'POST', body: JSON.stringify(data) }),
  setContractText: (id, text) => request(`/contracts/${id}/text`, { method: 'POST', body: JSON.stringify({ text }) }),
  uploadContractFile: (id, file) => {
    const form = new FormData()
    form.append('file', file)
    return fetch(`${BASE}/contracts/${id}/upload`, { method: 'POST', body: form }).then(r => r.json())
  },
  deleteContract: (id) => request(`/contracts/${id}`, { method: 'DELETE' }),
  getClauses: (id) => request(`/contracts/${id}/clauses`),

  // ── 审查 ──
  createReviewTask: (contractId) => request(`/contracts/${contractId}/review-tasks`, { method: 'POST' }),
  ensureReviewTask: (contractId) => request(`/contracts/${contractId}/review-tasks/ensure`, { method: 'POST' }),
  getReviewResults: (contractId) => request(`/contracts/${contractId}/review-results`),
  updateReviewResult: (resultId, data) =>
    request(`/review-results/${resultId}`, { method: 'PATCH', body: JSON.stringify(data) }),

  // ── 清单 ──
  getChecklists: (contractId) => request(`/contracts/${contractId}/checklists`),
  updateChecklistItem: (itemId, data) =>
    request(`/checklists/${itemId}`, { method: 'PATCH', body: JSON.stringify(data) }),

  // ── 知识库 ──
  getKnowledgeDocs: () => request('/knowledge/documents'),
  createKnowledgeDoc: (data) => request('/knowledge/documents', { method: 'POST', body: JSON.stringify(data) }),
  uploadKnowledgeFile: (docId, file) => {
    const form = new FormData()
    form.append('file', file)
    return fetch(`${BASE}/knowledge/documents/${docId}/upload`, { method: 'POST', body: form }).then(r => {
        if (!r.ok) return r.json().then(body => { throw new Error(body.detail || `HTTP ${r.status}`) })
        return r.json()
      })
  },
  indexDocument: (docId) => request(`/knowledge/documents/${docId}/index`, { method: 'POST' }),
  getKnowledgeContent: (docId) => request(`/knowledge/documents/${docId}/content`),
  deleteKnowledgeDoc: (id) => request(`/knowledge/documents/${id}`, { method: 'DELETE' }),

  // ── 报告 ──
  createReport: (contractId, format, generatedBy) =>
    request(`/contracts/${contractId}/reports`, { method: 'POST', body: JSON.stringify({ format, generated_by: generatedBy }) }),
  getReportStatus: (id) => request(`/reports/${id}`),
  getReportDownloadUrl: (id) => `${BASE}/reports/${id}/download`,
  getContractReports: (contractId) => request(`/contracts/${contractId}/reports`),
  getAllReports: (params = {}) => {
    const qs = new URLSearchParams(params).toString()
    return request(`/reports${qs ? `?${qs}` : ''}`)
  },

  // ── 审计 ──
  getAuditLogs: (params = {}) => {
    const qs = new URLSearchParams(params).toString()
    return request(`/audit-logs${qs ? `?${qs}` : ''}`)
  },
}
