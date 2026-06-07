// API 基础配置
const API_BASE = import.meta.env.DEV ? '/api/v1' : 'http://localhost:7898/api/v1'

// API 请求辅助函数
export async function api(endpoint, options = {}) {
  const url = `${API_BASE}${endpoint}`
  const config = {
    headers: {
      'Content-Type': 'application/json',
    },
    ...options
  }

  try {
    const response = await fetch(url, config)
    let data
    const contentType = response.headers.get('content-type')
    if (contentType && contentType.includes('application/json')) {
      data = await response.json()
    } else {
      const text = await response.text()
      throw new Error(`Server error (${response.status}): ${text}`)
    }

    if (!response.ok) {
      let errorMsg = data?.detail?.message || data?.detail?.error_type ||
                     data?.detail?.detail || data?.detail?.error ||
                     data?.detail || data?.error || data?.message || `HTTP ${response.status}`
      const error = new Error(errorMsg)
      error.data = data
      throw error
    }

    return data
  } catch (error) {
    console.error('API Error:', error)
    throw error
  }
}

// 等待后端就绪
export async function waitForBackend(maxWait = 60000, interval = 500) {
  const startTime = Date.now()
  while (Date.now() - startTime < maxWait) {
    try {
      await api('/health')
      return true
    } catch {
      await new Promise(r => setTimeout(r, interval))
    }
  }
  return false
}

// ========== 二期自动化 API ==========

// 启动自动化
export async function startAutomation(taskId, browserIds) {
  return api('/automation/start', {
    method: 'POST',
    body: JSON.stringify({ task_id: taskId, browser_ids: browserIds })
  })
}

// 暂停自动化
export async function pauseAutomation(taskId, browserId) {
  const body = browserId ? { browser_id: browserId } : { task_id: taskId }
  return api('/automation/pause', {
    method: 'POST',
    body: JSON.stringify(body)
  })
}

// 恢复自动化
export async function resumeAutomation(taskId, browserId) {
  const body = browserId ? { browser_id: browserId } : { task_id: taskId }
  return api('/automation/resume', {
    method: 'POST',
    body: JSON.stringify(body)
  })
}

// 停止自动化
export async function stopAutomation(taskId, browserId) {
  const body = browserId ? { browser_id: browserId } : { task_id: taskId }
  return api('/automation/stop', {
    method: 'POST',
    body: JSON.stringify(body)
  })
}

// 获取自动化状态
export async function getAutomationStatus(taskId, browserId) {
  const params = new URLSearchParams()
  if (taskId) params.append('task_id', taskId)
  if (browserId) params.append('browser_id', browserId)
  return api(`/automation/status?${params.toString()}`)
}

// 截图 + VLM 识别
export async function analyzeVision(taskId, browserId, options = {}) {
  return api('/vision/analyze', {
    method: 'POST',
    body: JSON.stringify({
      task_id: taskId,
      browser_id: browserId,
      skip_automation: options.skipAutomation || false,
      task_context: options.taskContext || null
    })
  })
}

// 人工介入回调
export async function humanCallback(taskId, interventionId, action) {
  return api('/human/callback', {
    method: 'POST',
    body: JSON.stringify({ task_id: taskId, intervention_id: interventionId, action })
  })
}

// 获取待处理人工介入
export async function getPendingInterventions() {
  return api('/human/pending')
}

// 生成画像
export async function generatePersona(taskId, slotId, requirements) {
  return api('/personas/generate', {
    method: 'POST',
    body: JSON.stringify({ task_id: taskId, slot_id: slotId, requirements })
  })
}

// 获取画像
export async function getPersona(taskId, slotId) {
  return api(`/personas?task_id=${taskId}&slot_id=${slotId}`)
}

// ========== 辅助函数 ==========

// 状态文本映射
export function getStatusText(status) {
  const statusMap = {
    'pending': '等待中',
    'running': '运行中',
    'completed': '已完成',
    'failed': '失败',
    'cancelled': '已取消',
    'idle': '空闲',
    'paused': '已暂停',
    'waiting_human': '等待人工'
  }
  return statusMap[status] || status
}

// 状态类型映射
export function getStatusType(status) {
  const typeMap = {
    'pending': 'info',
    'running': 'success',
    'completed': 'success',
    'failed': 'danger',
    'cancelled': 'warning',
    'idle': 'info',
    'paused': 'warning',
    'waiting_human': 'danger'
  }
  return typeMap[status] || 'info'
}

// 自动化状态文本
export function getAutomationStatusText(status) {
  const map = {
    'idle': '空闲',
    'running': '自动化中',
    'paused': '已暂停',
    'waiting_human': '等待人工',
    'completed': '已完成',
    'failed': '失败'
  }
  return map[status] || status || '未启动'
}

// 自动化状态标签类型
export function getAutomationStatusType(status) {
  const map = {
    'idle': 'info',
    'running': 'success',
    'paused': 'warning',
    'waiting_human': 'danger',
    'completed': 'success',
    'failed': 'danger'
  }
  return map[status] || 'info'
}

// 格式化日期时间
export function formatDateTime(dateStr) {
  if (!dateStr) return '-'
  const date = new Date(dateStr)
  return date.toLocaleString('zh-CN')
}

// 隐藏代理密码
export function maskProxyUrl(proxyUrl) {
  if (!proxyUrl) return ''
  const parts = proxyUrl.split(':')
  if (parts.length !== 4) return proxyUrl
  return `${parts[0]}:${parts[1]}:${parts[2]}:****`
}
