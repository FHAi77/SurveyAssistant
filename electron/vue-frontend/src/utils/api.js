// API base: use Electron IPC in production, Vite proxy in development.
// The main process tunnels requests to the local Python backend (port 7898).
const API_BASE = import.meta.env.DEV ? '/api/v1' : ''

// Core request helper: uses Electron IPC in packaged app, fetch otherwise.
async function request(method, path, body) {
  const endpoint = `${API_BASE}${path}`

  if (API_BASE === '') {
    // Packaged / portable mode: route through preload IPC bridge
    console.log('[API] IPC请求:', { method, path, body })
    const result = await window.electronAPI.api(method, path, body)
    console.log('[API] IPC响应 (raw):', JSON.stringify(result))
    if (!result.success) {
      const err = new Error(result.error || 'Backend request failed')
      err.data = { detail: result.error }
      console.log('[API] IPC错误，抛出异常:', err.message)
      throw err
    }
    // The main process wraps IPC responses as { success, data }.
    // If the backend itself returned { success, data } (e.g. activate
    // returns { success: false, error: '...' }), that inner success
    // lives in result.data.success — propagate it as an error so callers
    // that check response.success (not response.data.success) still work.
    if (result.data && result.data.success === false) {
      const err = new Error(result.data.error || 'Backend request failed')
      err.data = { detail: result.data.error }
      console.log('[API] 后端返回success=false，抛出异常:', err.message)
      throw err
    }
    console.log('[API] 返回result.data:', JSON.stringify(result.data))
    return result.data
  }

  // Development mode: use fetch (Vite proxies to localhost:7898)
  const config = {
    method: method || 'GET',
    headers: { 'Content-Type': 'application/json' },
  }
  if (body) config.body = JSON.stringify(body)

  const response = await fetch(endpoint, config)
  const data = await response.json()

  if (!response.ok) {
    const msg = data?.detail?.message || data?.detail?.error_type ||
      data?.detail?.detail || data?.detail?.error ||
      data?.detail || data?.error || data?.message || `HTTP ${response.status}`
    const err = new Error(msg)
    err.data = data
    throw err
  }
  return data
}

// Public API wrapper: all endpoints go through `request()`.
export async function api(endpoint, options = {}) {
  return request(options.method || 'GET', endpoint, options._body)
}

// Wait for Python backend to become ready.
export async function waitForBackend(maxWait = 60000, interval = 500) {
  const start = Date.now()
  while (Date.now() - start < maxWait) {
    try {
      const data = await request('GET', '/health')
      if (data) return true
    } catch { /* keep polling */ }
    await new Promise(r => setTimeout(r, interval))
  }
  return false
}

// ========== Automation API ==========

export async function startAutomation(taskId, browserIds) {
  return request('POST', '/automation/start', { task_id: taskId, browser_ids: browserIds })
}

export async function pauseAutomation(taskId, browserId) {
  const body = browserId ? { browser_id: browserId } : { task_id: taskId }
  return request('POST', '/automation/pause', body)
}

export async function resumeAutomation(taskId, browserId) {
  const body = browserId ? { browser_id: browserId } : { task_id: taskId }
  return request('POST', '/automation/resume', body)
}

export async function stopAutomation(taskId, browserId) {
  const body = browserId ? { browser_id: browserId } : { task_id: taskId }
  return request('POST', '/automation/stop', body)
}

export async function getAutomationStatus(taskId, browserId) {
  const params = new URLSearchParams()
  if (taskId) params.append('task_id', taskId)
  if (browserId) params.append('browser_id', browserId)
  return request('GET', `/automation/status?${params.toString()}`, null)
}

export async function setBrowserAutomationEnabled(browserIds, enabled) {
  return request('PATCH', `/browsers/batch-automation-enabled`, {
    browser_ids: browserIds,
    enabled,
  })
}

export async function analyzeVision(taskId, browserId, options = {}) {
  return request('POST', '/vision/analyze', {
    task_id: taskId,
    browser_id: browserId,
    skip_automation: options.skipAutomation || false,
    task_context: options.taskContext || null,
  })
}

export async function humanCallback(taskId, interventionId, action) {
  return request('POST', '/human/callback', {
    task_id: taskId,
    intervention_id: interventionId,
    action,
  })
}

export async function getPendingInterventions() {
  return request('GET', '/human/pending', null)
}

export async function generatePersona(taskId, slotId, requirements) {
  return request('POST', '/personas/generate', {
    task_id: taskId,
    slot_id: slotId,
    requirements,
  })
}

export async function getPersona(taskId, slotId) {
  return request('GET', `/personas?task_id=${taskId}&slot_id=${slotId}`, null)
}

// ========== Task API ==========

export async function getTasks() {
  return request('GET', '/tasks', null)
}

export async function createTask(data) {
  return request('POST', '/tasks', data)
}

export async function updateTask(taskId, data) {
  return request('PUT', `/tasks/${taskId}`, data)
}

export async function deleteTask(taskId) {
  return request('DELETE', `/tasks/${taskId}`, null)
}

export async function cancelTask(taskId) {
  return request('POST', `/tasks/${taskId}/cancel`, null)
}

// ========== Browser API ==========

export async function getBrowserProfiles() {
  return request('GET', '/profiles', null)
}

export async function launchBrowser(profileId) {
  return request('POST', '/browsers/launch', { profile_id: profileId })
}

export async function closeBrowser(browserId) {
  return request('POST', '/browsers/close', { browser_id: browserId })
}

// ========== Settings API ==========

export async function getSettings() {
  return request('GET', '/settings', null)
}

export async function updateSettings(data) {
  return request('PUT', '/settings', data)
}

// ========== License API ==========

export async function getLicenseStatus() {
  return request('GET', '/license/status', null)
}

export async function activateLicense(licenseKey) {
  return request('POST', '/license/activate', { license_key: licenseKey })
}

export async function deactivateLicense() {
  return request('POST', '/license/deactivate', null)
}

// ========== Proxy API ==========

export async function getProxies() {
  return request('GET', '/proxies', null)
}

export async function createProxy(data) {
  return request('POST', '/proxies', data)
}

export async function updateProxy(proxyId, data) {
  return request('PUT', `/proxies/${proxyId}`, data)
}

export async function deleteProxy(proxyId) {
  return request('DELETE', `/proxies/${proxyId}`, null)
}

// ========== Logs API ==========

export async function getLogs(params = {}) {
  const qs = new URLSearchParams(params).toString()
  return request('GET', `/logs${qs ? '?' + qs : ''}`, null)
}

// ========== Utilities ==========

export function getStatusText(status) {
  const map = {
    pending: '待执行', running: '运行中', completed: '已完成',
    failed: '失败', cancelled: '已取消', idle: '空闲',
    paused: '已暂停', waiting_human: '人工介入', waiting: '等待中',
  }
  return map[status] || status || status
}

export function getStatusType(status) {
  const map = {
    pending: 'info', running: 'success', completed: 'success',
    failed: 'danger', cancelled: 'warning', idle: 'info',
    paused: 'warning', waiting_human: 'danger', waiting: 'info',
  }
  return map[status] || 'info'
}

export function getAutomationStatusText(status) {
  const map = {
    idle: 'idle', running: 'running', paused: 'paused',
    waiting_human: 'waiting_human', completed: 'completed', failed: 'failed',
  }
  return map[status] || status || 'idle'
}

export function getAutomationStatusType(status) {
  const map = {
    idle: 'info', running: 'success', paused: 'warning',
    waiting_human: 'danger', completed: 'success', failed: 'danger',
  }
  return map[status] || 'info'
}

export function formatDateTime(str) {
  if (!str) return '-'
  let date
  // 处理多种日期格式
  if (typeof str === 'string') {
    // 如果是 "YYYY-MM-DD HH:mm:ss" 格式（无时区），直接作为北京时间处理
    if (/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/.test(str)) {
      const [datePart, timePart] = str.split(' ')
      const [y, m, d] = datePart.split('-')
      const [hh, mm, ss] = timePart.split(':')
      // 直接构造为本地时间（北京时间为本地时间）
      date = new Date(Number(y), Number(m) - 1, Number(d), Number(hh), Number(mm), Number(ss))
    } else {
      // ISO 格式或其他格式
      date = new Date(str)
    }
  } else {
    date = new Date(str)
  }
  if (isNaN(date.getTime())) return str
  // 使用 Intl.DateTimeFormat 获取北京时间
  const beijingFormatter = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false
  })
  // 格式化并调整为 YYYY-MM-DD HH:mm:ss 格式
  const parts = beijingFormatter.formatToParts(date)
  const get = (type) => parts.find(p => p.type === type)?.value || ''
  return `${get('year')}-${get('month')}-${get('day')} ${get('hour')}:${get('minute')}:${get('second')}`
}

export function maskProxyUrl(url) {
  if (!url) return ''
  const parts = url.split(':')
  return parts.length === 4
    ? `${parts[0]}:${parts[1]}:${parts[2]}:****`
    : url
}

// ========== Automation Config API ==========

export async function getAutomationConfig(taskId) {
  return request('GET', `/tasks/${taskId}/automation-config`, null)
}

export async function updateAutomationConfig(taskId, data) {
  return request('PUT', `/tasks/${taskId}/automation-config`, data)
}

export async function resetAutomationConfig(taskId) {
  return request('POST', `/tasks/${taskId}/automation-config/reset`, null)
}

export async function getDefaultAutomationConfig() {
  return request('GET', '/tasks/automation-config/default', null)
}
