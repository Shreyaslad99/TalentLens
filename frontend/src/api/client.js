import { USE_MOCKS, withMockLabel } from './mocks'

export class ApiError extends Error {
  constructor(message, status, detail = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

export function getCookie(name) {
  if (typeof document === 'undefined') return ''
  const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  const match = document.cookie.match(new RegExp(`(?:^|; )${escaped}=([^;]*)`))
  return match ? decodeURIComponent(match[1]) : ''
}

function formatErrorMessage(status, rawDetail, fallbackText) {
  if (Array.isArray(rawDetail)) {
    const msgs = rawDetail.map((d) => d?.msg || JSON.stringify(d)).join('; ')
    return msgs || `Validation error (${status})`
  }
  if (typeof rawDetail === 'string' && rawDetail.trim()) {
    return rawDetail
  }
  switch (status) {
    case 401:
      return 'Authentication required. Please sign in to continue.'
    case 403:
      return 'Access denied. You do not have permission for this action.'
    case 422:
      return 'Validation error. Please check your input and try again.'
    case 429:
      return 'Too many requests. Please wait a moment and try again.'
    default:
      return fallbackText || `Request failed with status ${status}`
  }
}

export async function apiRequest(path, options = {}) {
  if (USE_MOCKS && options.mockFallback) {
    return withMockLabel(options.mockFallback)
  }

  const method = (options.method || 'GET').toUpperCase()
  const headers = { ...(options.headers || {}) }

  let body = options.body
  if (body && !(body instanceof FormData) && typeof body === 'object' && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(body)
  }

  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const csrf = getCookie('csrf_token')
    if (csrf && !headers['X-CSRF-Token']) {
      headers['X-CSRF-Token'] = csrf
    }
  }

  const response = await fetch(path, {
    ...options,
    method,
    headers,
    body,
    credentials: 'same-origin',
  })

  if (!response.ok) {
    let rawDetail = null
    try {
      const errJson = await response.json()
      rawDetail = errJson?.detail ?? errJson?.message ?? null
    } catch {
      rawDetail = null
    }
    const msg = formatErrorMessage(response.status, rawDetail, response.statusText)
    throw new ApiError(msg, response.status, rawDetail)
  }

  if (options.rawResponse) {
    return response
  }

  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return response.json()
  }
  return response.text()
}

export const authApi = {
  getSession: () => apiRequest('/api/auth/session'),
  getMe: () => apiRequest('/api/auth/me'),
  getCsrf: () => apiRequest('/api/auth/csrf'),
  login: ({ identifier, email, password }) =>
    apiRequest('/api/auth/login', {
      method: 'POST',
      body: { identifier, email, password },
    }),
  register: ({ email, password, consent }) =>
    apiRequest('/api/auth/register', {
      method: 'POST',
      body: { email, password, consent },
    }),
  logout: () => apiRequest('/api/auth/logout', { method: 'POST' }),
}

export const jobsApi = {
  listPublic: () => apiRequest('/api/jobs/public'),
  getPublic: (jobId) => apiRequest(`/api/jobs/public/${jobId}`),
  listAdmin: () => apiRequest('/api/jobs/'),
  getAdmin: (jobId) => apiRequest(`/api/jobs/${jobId}`),
  create: (payload) => apiRequest('/api/jobs/', { method: 'POST', body: payload }),
  update: (jobId, payload) => apiRequest(`/api/jobs/${jobId}`, { method: 'PUT', body: payload }),
  suggestSkills: (jdText) =>
    apiRequest('/api/jobs/suggest-skills', { method: 'POST', body: { jd_text: jdText } }),
}

export const applicationsApi = {
  apply: ({ jobId, consent, file }) => {
    const form = new FormData()
    form.append('job_id', String(jobId))
    form.append('consent', String(Boolean(consent)))
    form.append('file', file)
    return apiRequest('/api/applications/apply', { method: 'POST', body: form })
  },
  myApplications: () => apiRequest('/api/applications/me'),
  updateStatus: (applicationId, newStatus) => {
    const form = new FormData()
    form.append('new_status', newStatus)
    return apiRequest(`/api/applications/status/${applicationId}`, { method: 'PATCH', body: form })
  },
  getVersions: (applicationId) => apiRequest(`/api/applications/versions/${applicationId}`),
}

export const candidatesApi = {
  getProfile: () => apiRequest('/api/candidates/me'),
  selfCheck: ({ jdText, consent, file, resumeText, skillsJson }) => {
    const form = new FormData()
    form.append('jd_text', jdText)
    form.append('consent', String(Boolean(consent)))
    if (file) form.append('file', file)
    if (resumeText) form.append('resume_text', resumeText)
    if (skillsJson) form.append('skills_json', skillsJson)
    return apiRequest('/api/candidates/self-check', { method: 'POST', body: form })
  },
  deleteMyData: () => apiRequest('/api/candidates/me/data', { method: 'DELETE' }),
}

export const adminApi = {
  getRanked: (jobId, params = {}) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') {
        qs.set(k, String(v))
      }
    })
    const query = qs.toString() ? `?${qs.toString()}` : ''
    return apiRequest(`/api/admin/jobs/${jobId}/ranked${query}`)
  },
  exportCsv: (jobId, params = {}) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') {
        qs.set(k, String(v))
      }
    })
    const query = qs.toString() ? `?${qs.toString()}` : ''
    return apiRequest(`/api/admin/jobs/${jobId}/export.csv${query}`, { rawResponse: true })
  },
  getApplicationDetail: (applicationId) => apiRequest(`/api/admin/applications/${applicationId}`),
  downloadResumeUrl: (applicationId) => `/api/admin/applications/${applicationId}/resume`,
  analyzeJob: (jobId, { applicationIds = null, force = false } = {}) =>
    apiRequest(`/api/admin/jobs/${jobId}/analyze`, {
      method: 'POST',
      body: { application_ids: applicationIds, force },
    }),
  compareCandidates: (jobId, applicationIds) =>
    apiRequest(`/api/admin/jobs/${jobId}/compare`, {
      method: 'POST',
      body: { application_ids: applicationIds },
    }),
  deleteApplication: (applicationId) =>
    apiRequest(`/api/admin/applications/${applicationId}`, { method: 'DELETE' }),
  purgeRetention: (days) => {
    const query = days ? `?days=${encodeURIComponent(days)}` : ''
    return apiRequest(`/api/admin/retention/purge${query}`, { method: 'POST' })
  },
  getAuditLogs: (limit = 100) => apiRequest(`/api/admin/audit-logs?limit=${limit}`),
  getSettings: () => apiRequest('/api/admin/settings'),
  updateSettings: (payload) => apiRequest('/api/admin/settings', { method: 'PUT', body: payload }),
}
