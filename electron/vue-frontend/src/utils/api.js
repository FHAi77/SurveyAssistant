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

// 状态文本映射
export function getStatusText(status) {
  const statusMap = {
    'pending': '等待中',
    'running': '运行中',
    'completed': '已完成',
    'failed': '失败',
    'cancelled': '已取消'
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
    'cancelled': 'warning'
  }
  return typeMap[status] || 'info'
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
