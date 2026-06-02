/**
 * Survey Assistant - 前端应用
 * 
 * 作者: zhandi1949@gmail.com wx:fhai7890
 * 
 * 提供任务管理、用户画像、系统配置、日志查看等功能的单页应用
 */

const API_BASE = 'http://localhost:7898/api/v1';

// State management
const state = {
  currentPage: 'tasks',
  tasks: [],
  settings: null,
  octoConnected: false,
  pythonConnected: false,
  backendConnecting: true,  // 初始状态为连接中
  editingVlm: false,
  editingOcto: false,
  editingApp: false,
  darkMode: false,  // 主题模式
  licenseInfo: null,  // 授权信息
  licenseChecked: false  // 是否已检查授权
};

// API helper
async function api(endpoint, options = {}) {
  const url = `${API_BASE}${endpoint}`;
  const config = {
    headers: {
      'Content-Type': 'application/json',
    },
    ...options
  };

  try {
    const response = await fetch(url, config);

    // 尝试解析响应为 JSON
    let data;
    const contentType = response.headers.get('content-type');
    if (contentType && contentType.includes('application/json')) {
      data = await response.json();
    } else {
      // 非 JSON 响应
      const text = await response.text();
      throw new Error(`Server error (${response.status}): ${text}`);
    }

    if (!response.ok) {
      // 从 JSON 响应中提取错误信息，包括 traceback
      let errorMsg = data?.detail?.message || data?.detail?.error_type ||
                     data?.detail?.detail || data?.detail?.error ||
                     data?.detail || data?.error || data?.message || `HTTP ${response.status}`;
      const traceback = data?.detail?.traceback || data?.traceback || '';
      const error = new Error(errorMsg);
      error.traceback = traceback;
      error.data = data;
      throw error;
    }

    return data;
  } catch (error) {
    console.error('API Error:', error);
    throw error;
  }
}

// ============== Pages ==============

// 初始页面框架（不加载数据，显示加载状态）
function renderInitialPage() {
  const content = document.getElementById('mainContent');
  content.innerHTML = `
    <div class="page-header flex flex-between flex-center mb-16">
      <h1 class="page-title">任务管理</h1>
      <button class="btn btn-primary" disabled>新建任务</button>
    </div>
    <div class="card">
      <div class="loading">
        <div style="text-align: center; padding: 40px;">
          <div style="font-size: 16px; color: #666; margin-bottom: 16px;">正在连接后端服务...</div>
          <div style="font-size: 14px; color: #999;">请稍候</div>
        </div>
      </div>
    </div>
  `;
}

function renderTasksPage() {
  return `
    <div class="page-header flex flex-between flex-center mb-16">
      <h1 class="page-title">任务管理</h1>
      <button class="btn btn-primary" onclick="showCreateTaskModal()">新建任务</button>
    </div>

    <div class="card">
      <div class="flex gap-16 mb-16">
        <select class="form-input" style="width: 150px;" onchange="filterTasks('status', this.value)">
          <option value="">全部状态</option>
          <option value="pending">等待中</option>
          <option value="running">运行中</option>
          <option value="completed">已完成</option>
          <option value="failed">失败</option>
          <option value="cancelled">已取消</option>
        </select>
      </div>

      <div id="tasksTable">
        ${renderTasksTable()}
      </div>
    </div>

    ${renderCreateTaskModal()}
  `;
}

function renderTasksTable() {
  if (state.tasks.length === 0) {
    return '<div class="loading">暂无任务</div>';
  }

  return `
    <table class="table">
      <thead>
        <tr>
          <th>任务名称</th>
          <th>状态</th>
          <th>运行中</th>
          <th>创建时间</th>
          <th>操作</th>
        </tr>
      </thead>
      <tbody>
        ${state.tasks.map(task => `
          <tr>
            <td>${escapeHtml(task.name)}</td>
            <td><span class="badge badge-${task.status}">${getStatusText(task.status)}</span></td>
            <td>${task.running_windows || 0}</td>
            <td>${formatDateTime(task.created_at)}</td>
            <td>
              <button class="btn btn-default" onclick="viewTask(${task.id})">详情</button>
              <button class="btn btn-primary" onclick="startTask(${task.id})">启动</button>
              ${task.running_windows > 0 ? `<button class="btn btn-danger" onclick="stopTask(${task.id})">停止</button>` : ''}
              <button class="btn btn-default" onclick="editTask(${task.id})">修改</button>
              <button class="btn btn-danger" onclick="deleteTask(${task.id})">删除</button>
            </td>
          </tr>
        `).join('')}
      </tbody>
    </table>
  `;
}

function renderCreateTaskModal() {
  return `
    <div id="createTaskModal" class="modal-overlay hidden">
      <div class="modal">
        <div class="modal-header">
          <h2 class="modal-title">新建任务</h2>
          <button class="modal-close" onclick="hideCreateTaskModal()">&times;</button>
        </div>
        <div class="modal-body">
          <form id="createTaskForm" onsubmit="createTask(event)">
            <div class="form-group">
              <label class="form-label">任务名称 *</label>
              <input type="text" name="name" class="form-input" placeholder="给任务起个名字" required>
            </div>
            <div class="form-group">
              <label class="form-label">问卷链接 *</label>
              <input type="url" name="url" class="form-input" placeholder="https://survey.example.com" required>
            </div>
            <div class="form-group">
              <label class="form-label">代理配置</label>
              <input type="text" name="proxy_url" class="form-input" placeholder="us.cliproxy.io:3010:username:password（可选）">
              <small class="form-hint">格式: host:port:username:password，留空则不使用代理</small>
            </div>
          </form>
        </div>
        <div class="modal-footer">
          <button class="btn btn-default" onclick="hideCreateTaskModal()">取消</button>
          <button class="btn btn-primary" onclick="document.getElementById('createTaskForm').requestSubmit()">创建任务</button>
        </div>
      </div>
    </div>
  `;
}

// 启动任务弹窗 - 填写窗口数量
function renderStartTaskModal(taskId) {
  const task = state.tasks.find(t => t.id === taskId);
  if (!task) return '';
  
  return `
    <div id="startTaskModal" class="modal-overlay">
      <div class="modal">
        <div class="modal-header">
          <h2 class="modal-title">启动任务: ${escapeHtml(task.name)}</h2>
          <button class="modal-close" onclick="closeStartTaskModal()">&times;</button>
        </div>
        <div class="modal-body">
          <form id="startTaskForm" onsubmit="doStartTask(${taskId}, event)">
            <div class="form-group">
              <label class="form-label">启动窗口数量 * (1-20)</label>
              <input type="number" name="count" class="form-input" min="1" max="20" value="1" required>
              <small class="form-hint">本次启动的独立窗口数量</small>
            </div>
            <div class="form-group">
              <label class="form-label">问卷链接</label>
              <input type="text" class="form-input" value="${escapeHtml(task.url)}" disabled>
              <small class="form-hint">使用任务配置的链接</small>
            </div>
            <div class="form-group">
              <label class="form-label">代理配置</label>
              <input type="text" class="form-input" value="${task.proxy_url ? escapeHtml(task.proxy_url) : '不使用代理'}" disabled>
              <small class="form-hint">使用任务配置的代理</small>
            </div>
          </form>
        </div>
        <div class="modal-footer">
          <button class="btn btn-default" onclick="closeStartTaskModal()">取消</button>
          <button class="btn btn-primary" onclick="document.getElementById('startTaskForm').requestSubmit()">确认启动</button>
        </div>
      </div>
    </div>
  `;
}

function closeStartTaskModal() {
  const modal = document.getElementById('startTaskModal');
  if (modal) modal.remove();
}

async function doStartTask(taskId, event) {
  event.preventDefault();
  const form = event.target;
  const formData = new FormData(form);
  const count = parseInt(formData.get('count'));

  try {
    await api(`/tasks/${taskId}/start`, {
      method: 'POST',
      body: JSON.stringify({ count })
    });
    closeStartTaskModal();
    loadTasks();
    showSuccess(`任务已启动，正在创建 ${count} 个窗口...`);
  } catch (error) {
    showError('启动任务失败: ' + error.message);
  }
}

function renderTaskDetailPage(taskId) {
  const task = state.tasks.find(t => t.id === taskId);
  if (!task) {
    return '<div class="error-message">任务不存在</div>';
  }
  
  return `
    <div class="page-header flex flex-between flex-center mb-16">
      <div class="flex gap-16 flex-center">
        <button class="btn btn-default" onclick="navigateTo('tasks')">&larr; 返回</button>
        <h1 class="page-title">${escapeHtml(task.name)}</h1>
      </div>
      ${task.status === 'running' ? '<button class="btn btn-danger" onclick="cancelTask(' + task.id + ')">取消任务</button>' : ''}
    </div>
    
    <div class="grid grid-2">
      <div class="card">
        <h3 class="card-title">任务信息</h3>
        <div class="browser-card-body">
          <p><strong>问卷链接:</strong> <a href="${task.url}" target="_blank">${task.url}</a></p>
          <p><strong>状态:</strong> <span class="badge badge-${task.status}">${getStatusText(task.status)}</span></p>
          <p><strong>数量:</strong> ${task.count}</p>
          <p><strong>代理配置:</strong> ${task.proxy_url ? maskProxyUrl(task.proxy_url) : '不使用代理'}</p>
          <p><strong>创建时间:</strong> ${formatDateTime(task.created_at)}</p>
          ${task.error_message ? `<p><strong>错误信息:</strong> <span style="color: #ff4d4f;">${task.error_message}</span></p>` : ''}
        </div>
      </div>
      
      <div class="card">
        <h3 class="card-title">浏览器状态</h3>
        <div id="browsersGrid" class="grid grid-3">
          ${task.browsers ? task.browsers.map((b, i) => renderBrowserCard(b, i + 1)).join('') : '<div>暂无浏览器</div>'}
        </div>
      </div>
    </div>
  `;
}

function renderBrowserCard(browser, index) {
  const statusClass = browser.status === 'running' ? 'connected' : 
                      browser.status === 'error' ? 'disconnected' : '';
  
  return `
    <div class="browser-card">
      <div class="browser-card-header">
        <span class="browser-card-title">浏览器 ${index}</span>
        <span class="status-dot ${statusClass}"></span>
      </div>
      <div class="browser-card-body">
        <p>状态: ${browser.status}</p>
        ${browser.started_at ? `<p>启动: ${formatDateTime(browser.started_at)}</p>` : ''}
      </div>
      <div class="browser-card-actions">
        ${browser.status === 'running' ? `
          <button class="btn btn-default" onclick="screenshotBrowser(${browser.id})">截图</button>
          <button class="btn btn-danger" onclick="closeBrowser(${browser.id})">关闭</button>
        ` : ''}
      </div>
    </div>
  `;
}



function renderSettingsPage() {
  if (!state.settings) {
    return '<div class="loading">加载中...</div>';
  }

  const octo = state.settings.octo || {};
  const vlm = state.settings.vlm || {};
  const llm = state.settings.llm || {};
  const app = state.settings.app || {};

  return `
    <h1 class="page-title">系统配置</h1>

    <!-- Octo Browser Config -->
    <div class="card">
      <div class="flex flex-between flex-center">
        <h3 class="card-title" style="margin-bottom: 0;">Octo Browser 配置</h3>
        <button class="btn btn-default" onclick="toggleEdit('octo')">
          ${state.editingOcto ? '取消' : '编辑'}
        </button>
      </div>

      ${state.editingOcto ? renderOctoEditForm(octo) : renderOctoDisplay(octo)}
    </div>

    <!-- VLM Config -->
    <div class="card">
      <div class="flex flex-between flex-center">
        <h3 class="card-title" style="margin-bottom: 0;">VLM 配置 (阿里百炼)</h3>
        <button class="btn btn-default" onclick="toggleEdit('vlm')">
          ${state.editingVlm ? '取消' : '编辑'}
        </button>
      </div>

      ${state.editingVlm ? renderVlmEditForm(vlm) : renderVlmDisplay(vlm)}
    </div>

    <!-- LLM Config -->
    <div class="card">
      <div class="flex flex-between flex-center">
        <h3 class="card-title" style="margin-bottom: 0;">LLM 配置 (阿里百炼 - 画像生成)</h3>
        <button class="btn btn-default" onclick="toggleEdit('llm')">
          ${state.editingLlm ? '取消' : '编辑'}
        </button>
      </div>

      ${state.editingLlm ? renderLlmEditForm(llm) : renderLlmDisplay(llm)}
    </div>

    <!-- App Config -->
    <div class="card">
      <div class="flex flex-between flex-center">
        <h3 class="card-title" style="margin-bottom: 0;">应用设置</h3>
        <button class="btn btn-default" onclick="toggleEdit('app')">
          ${state.editingApp ? '取消' : '编辑'}
        </button>
      </div>

      ${state.editingApp ? renderAppEditForm(app) : renderAppDisplay(app)}
    </div>
  `;
}

function renderOctoDisplay(octo) {
  return `
    <div class="mt-16 browser-card-body">
      <p><strong>API 地址:</strong> ${octo.api_url || 'http://localhost:58888'}</p>
      <p><strong>最大 Profile 数:</strong> ${octo.max_profiles || 20}</p>
      <p><strong>启动超时:</strong> ${octo.launch_timeout || 60} 秒</p>
      <p class="mt-8">
        <button class="btn btn-primary" onclick="testOctoConnection()">检查连接</button>
        <span id="octoStatus" class="ml-8"></span>
      </p>
    </div>
  `;
}

function renderOctoEditForm(octo) {
  return `
    <form id="octoForm" class="mt-16">
      <div class="form-group">
        <label class="form-label">API 地址</label>
        <input type="text" id="octoApiUrl" class="form-input" value="${octo.api_url || 'http://localhost:58888'}">
      </div>
      <div class="form-group">
        <label class="form-label">最大 Profile 数</label>
        <input type="number" id="octoMaxProfiles" class="form-input" value="${octo.max_profiles || 20}" min="1" max="100">
      </div>
      <div class="form-group">
        <label class="form-label">启动超时 (秒)</label>
        <input type="number" id="octoLaunchTimeout" class="form-input" value="${octo.launch_timeout || 60}" min="10" max="300">
      </div>
      <button type="button" class="btn btn-primary" onclick="saveOctoSettings()">保存</button>
    </form>
  `;
}

function renderVlmDisplay(vlm) {
  return `
    <div class="mt-16 browser-card-body">
      <p><strong>API 地址:</strong> ${vlm.api_url || '-'}</p>
      <p><strong>API Key:</strong> ${vlm.api_key_masked || vlm.api_key ? '********' : '未配置'}</p>
      <p><strong>模型:</strong> ${vlm.model || 'qwen3.5-plus'}</p>
    </div>
  `;
}

function renderVlmEditForm(vlm) {
  return `
    <form id="vlmForm" class="mt-16">
      <div class="form-group">
        <label class="form-label">API 地址</label>
        <input type="text" id="vlmApiUrl" class="form-input" value="${vlm.api_url || 'https://dashscope.aliyuncs.com/compatible-mode/v1'}">
      </div>
      <div class="form-group">
        <label class="form-label">API Key</label>
        <input type="password" id="vlmApiKey" class="form-input" value="${vlm.api_key || ''}" placeholder="输入新的 API Key 以更新">
        <small style="color: #999;">留空则保持原密码</small>
      </div>
      <div class="form-group">
        <label class="form-label">模型名称</label>
        <input type="text" id="vlmModel" class="form-input" value="${vlm.model || 'qwen3.5-plus'}">
      </div>
      <button type="button" class="btn btn-primary" onclick="saveVlmSettings()">保存</button>
    </form>
  `;
}

function renderLlmDisplay(llm) {
  return `
    <div class="mt-16 browser-card-body">
      <p><strong>API 地址:</strong> ${llm.api_url || '-'}</p>
      <p><strong>API Key:</strong> ${llm.api_key_masked || llm.api_key ? '********' : '未配置'}</p>
      <p><strong>模型:</strong> ${llm.model || 'deepseek-v3.2'}</p>
    </div>
  `;
}

function renderLlmEditForm(llm) {
  return `
    <form id="llmForm" class="mt-16">
      <div class="form-group">
        <label class="form-label">API 地址</label>
        <input type="text" id="llmApiUrl" class="form-input" value="${llm.api_url || 'https://dashscope.aliyuncs.com/compatible-mode/v1'}">
      </div>
      <div class="form-group">
        <label class="form-label">API Key</label>
        <input type="password" id="llmApiKey" class="form-input" value="${llm.api_key || ''}" placeholder="输入新的 API Key 以更新">
        <small style="color: #999;">留空则保持原密码</small>
      </div>
      <div class="form-group">
        <label class="form-label">模型名称</label>
        <input type="text" id="llmModel" class="form-input" value="${llm.model || 'deepseek-v3.2'}">
      </div>
      <button type="button" class="btn btn-primary" onclick="saveLlmSettings()">保存</button>
    </form>
  `;
}

function renderAppDisplay(app) {
  return `
    <div class="mt-16 browser-card-body">
      <p><strong>HTTP 服务端口:</strong> ${app.http_port || 7898}</p>
      <p><strong>日志级别:</strong> ${app.log_level || 'INFO'}</p>
      <p><strong>最大并发浏览器:</strong> ${app.max_concurrent_browsers || 5}</p>
      <p><strong>浏览器启动间隔:</strong> ${app.browser_launch_delay || 2} 秒</p>
    </div>
  `;
}

function renderAppEditForm(app) {
  return `
    <form id="appForm" class="mt-16">
      <div class="form-group">
        <label class="form-label">HTTP 服务端口</label>
        <input type="number" id="appHttpPort" class="form-input" value="${app.http_port || 7898}" min="1024" max="65535">
      </div>
      <div class="form-group">
        <label class="form-label">日志级别</label>
        <select id="appLogLevel" class="form-input">
          <option value="DEBUG" ${app.log_level === 'DEBUG' ? 'selected' : ''}>DEBUG</option>
          <option value="INFO" ${app.log_level === 'INFO' ? 'selected' : ''}>INFO</option>
          <option value="WARNING" ${app.log_level === 'WARNING' ? 'selected' : ''}>WARNING</option>
          <option value="ERROR" ${app.log_level === 'ERROR' ? 'selected' : ''}>ERROR</option>
        </select>
      </div>
      <div class="form-group">
        <label class="form-label">最大并发浏览器数</label>
        <input type="number" id="appMaxConcurrent" class="form-input" value="${app.max_concurrent_browsers || 5}" min="1" max="50">
      </div>
      <div class="form-group">
        <label class="form-label">浏览器启动间隔 (秒)</label>
        <input type="number" id="appLaunchDelay" class="form-input" value="${app.browser_launch_delay || 2}" min="0" max="60">
      </div>
      <button type="button" class="btn btn-primary" onclick="saveAppSettings()">保存</button>
    </form>
  `;
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// ============== Helper Functions ==============

function getStatusText(status) {
  const statusMap = {
    'pending': '等待中',
    'running': '运行中',
    'completed': '已完成',
    'failed': '失败',
    'cancelled': '已取消'
  };
  return statusMap[status] || status;
}

function maskProxyUrl(proxyUrl) {
  if (!proxyUrl) return '';
  const parts = proxyUrl.split(':');
  if (parts.length !== 4) return proxyUrl;
  // 隐藏密码
  return `${parts[0]}:${parts[1]}:${parts[2]}:****`;
}

function truncateUrl(url, maxLen = 50) {
  if (!url) return '';
  if (url.length <= maxLen) return url;
  return url.substring(0, maxLen) + '...';
}

function formatDateTime(dateStr) {
  if (!dateStr) return '-';
  const date = new Date(dateStr);
  return date.toLocaleString('zh-CN');
}

function formatTime(dateStr) {
  if (!dateStr) return '';
  const date = new Date(dateStr);
  return date.toLocaleTimeString('zh-CN');
}

// ============== Navigation ==============

function navigateTo(page, param = null) {
  state.currentPage = page;

  document.querySelectorAll('.nav-item').forEach(item => {
    item.classList.toggle('active', item.dataset.page === page);
  });

  const content = document.getElementById('mainContent');
  switch (page) {
    case 'tasks':
      content.innerHTML = param ? renderTaskDetailPage(param) : renderTasksPage();
      if (!param) loadTasks();
      else loadTaskDetail(param);
      break;
    case 'license':
      content.innerHTML = renderLicensePage();
      loadLicenseInfo();
      break;
    case 'settings':
      content.innerHTML = renderSettingsPage();
      loadSettings();
      break;
  }
}

// ============== Task Operations ==============

async function loadTasks() {
  try {
    const response = await api('/tasks');
    state.tasks = response.data.items;
    document.getElementById('tasksTable').innerHTML = renderTasksTable();
  } catch (error) {
    showError('加载任务失败: ' + error.message);
  }
}

async function loadTaskDetail(taskId) {
  try {
    const response = await api(`/tasks/${taskId}`);
    const task = response.data;
    state.tasks = state.tasks.map(t => t.id === taskId ? task : t);

    const content = document.getElementById('mainContent');
    if (content.innerHTML.includes('任务详情')) {
      content.innerHTML = renderTaskDetailPage(taskId);
    }
  } catch (error) {
    showError('加载任务详情失败: ' + error.message);
  }
}

function showCreateTaskModal() {
  document.getElementById('createTaskModal').classList.remove('hidden');
}

function hideCreateTaskModal() {
  document.getElementById('createTaskModal').classList.add('hidden');
}

async function createTask(event) {
  event.preventDefault();
  const form = event.target;
  const formData = new FormData(form);

  // 验证代理格式
  let proxyUrl = formData.get('proxy_url');
  if (proxyUrl && proxyUrl.trim()) {
    const parts = proxyUrl.split(':');
    if (parts.length !== 4) {
      showError('代理格式错误，应为: host:port:username:password');
      return;
    }
    if (isNaN(parseInt(parts[1]))) {
      showError('代理端口必须是数字');
      return;
    }
  } else {
    proxyUrl = null;
  }

  const data = {
    name: formData.get('name'),
    url: formData.get('url'),
    proxy_url: proxyUrl
  };

  try {
    await api('/tasks', {
      method: 'POST',
      body: JSON.stringify(data)
    });
    hideCreateTaskModal();
    loadTasks();
    showSuccess('任务创建成功');
  } catch (error) {
    console.error('创建任务失败:', error);
    const errType = error.data?.error || (typeof error.data?.detail === 'object' ? error.data.detail.error_type : null);
    const errMsg = errType ? `${errType}: ${error.message}` : error.message;
    showError(errMsg);
  }
}

// 停止任务 - 关闭所有该任务的窗口
async function stopTask(taskId) {
  if (!confirm('确定要停止此任务吗？这将关闭所有运行中的窗口。')) return;

  try {
    await api(`/tasks/${taskId}/stop`, { method: 'POST' });
    loadTasks();
    showSuccess('任务已停止，所有窗口已关闭');
  } catch (error) {
    showError('停止任务失败: ' + error.message);
  }
}

async function deleteTask(taskId) {
  if (!confirm('确定要删除此任务吗？这将删除该任务相关的所有数据，包括所有窗口记录。')) return;

  try {
    await api(`/tasks/${taskId}`, { method: 'DELETE' });
    navigateTo('tasks');
    showSuccess('任务已删除');
  } catch (error) {
    showError('删除任务失败: ' + error.message);
  }
}

function viewTask(taskId) {
  navigateTo('tasks', taskId);
}

async function startTask(taskId) {
  // 显示启动弹窗，让用户填写窗口数量
  const modalHtml = renderStartTaskModal(taskId);
  document.getElementById('mainContent').insertAdjacentHTML('beforeend', modalHtml);
}

async function editTask(taskId) {
  const task = state.tasks.find(t => t.id === taskId);
  if (!task) {
    showError('任务不存在');
    return;
  }
  
  // 显示编辑模态框
  const modalHtml = renderEditTaskModal(task);
  document.getElementById('mainContent').insertAdjacentHTML('beforeend', modalHtml);
}

function renderEditTaskModal(task) {
  return `
    <div id="editTaskModal" class="modal-overlay">
      <div class="modal">
        <div class="modal-header">
          <h2 class="modal-title">编辑任务</h2>
          <button class="modal-close" onclick="closeEditTaskModal()">&times;</button>
        </div>
        <div class="modal-body">
          <form id="editTaskForm" onsubmit="updateTask(${task.id}, event)">
            <div class="form-group">
              <label class="form-label">任务名称 *</label>
              <input type="text" name="name" class="form-input" value="${escapeHtml(task.name)}" required>
            </div>
            <div class="form-group">
              <label class="form-label">问卷链接 *</label>
              <input type="url" name="url" class="form-input" value="${escapeHtml(task.url)}" required>
            </div>
            <div class="form-group">
              <label class="form-label">代理配置</label>
              <input type="text" name="proxy_url" class="form-input" value="${task.proxy_url ? escapeHtml(task.proxy_url) : ''}" placeholder="us.cliproxy.io:3010:username:password（可选）">
              <small class="form-hint">格式: host:port:username:password，留空则不使用代理</small>
            </div>
          </form>
        </div>
        <div class="modal-footer">
          <button class="btn btn-default" onclick="closeEditTaskModal()">取消</button>
          <button class="btn btn-primary" onclick="document.getElementById('editTaskForm').requestSubmit()">保存修改</button>
        </div>
      </div>
    </div>
  `;
}

function closeEditTaskModal() {
  const modal = document.getElementById('editTaskModal');
  if (modal) modal.remove();
}

async function updateTask(taskId, event) {
  event.preventDefault();
  const form = event.target;
  const formData = new FormData(form);

  // 验证代理格式
  let proxyUrl = formData.get('proxy_url');
  console.log('表单代理值:', proxyUrl, '类型:', typeof proxyUrl);
  
  if (proxyUrl && proxyUrl.trim()) {
    const parts = proxyUrl.split(':');
    if (parts.length !== 4) {
      showError('代理格式错误，应为: host:port:username:password');
      return;
    }
    if (isNaN(parseInt(parts[1]))) {
      showError('代理端口必须是数字');
      return;
    }
  } else {
    // 清空代理时设置为空字符串
    proxyUrl = '';
  }
   
  console.log('提交代理值:', proxyUrl);

  const data = {
    name: formData.get('name'),
    url: formData.get('url'),
    proxy_url: proxyUrl
  };
  
  console.log('提交数据:', data);
  console.log('JSON 字符串:', JSON.stringify(data));

  try {
    const response = await api(`/tasks/${taskId}`, {
      method: 'PUT',
      body: JSON.stringify(data)
    });
    console.log('后端返回:', response);
    closeEditTaskModal();
    loadTasks();
    showSuccess('任务更新成功');
  } catch (error) {
    console.error('更新任务失败:', error);
    showError('更新任务失败: ' + error.message);
  }
}

function filterTasks(type, value) {
  loadTasks();
}

// ============== Settings Operations ==============

async function loadSettings() {
  try {
    const response = await api('/settings');
    state.settings = response.data;
    if (state.currentPage === 'settings') {
      document.getElementById('mainContent').innerHTML = renderSettingsPage();
    }
  } catch (error) {
    console.error('Failed to load settings:', error);
  }
}

function toggleEdit(section) {
  switch (section) {
    case 'octo':
      state.editingOcto = !state.editingOcto;
      break;
    case 'vlm':
      state.editingVlm = !state.editingVlm;
      break;
    case 'llm':
      state.editingLlm = !state.editingLlm;
      break;
    case 'app':
      state.editingApp = !state.editingApp;
      break;
  }
  document.getElementById('mainContent').innerHTML = renderSettingsPage();
}

async function testOctoConnection() {
  const statusEl = document.getElementById('octoStatus');
  statusEl.textContent = '检查中...';
  statusEl.style.color = '#999';
  
  try {
    const response = await api('/settings/octo/test', { method: 'POST' });
    if (response.data.connected) {
      statusEl.textContent = '✓ 已连接';
      statusEl.style.color = '#52c41a';
      state.octoConnected = true;
    } else {
      statusEl.textContent = '✗ ' + response.data.message;
      statusEl.style.color = '#ff4d4f';
      state.octoConnected = false;
    }
    updateStatusIndicators();
  } catch (error) {
    statusEl.textContent = '✗ 连接失败';
    statusEl.style.color = '#ff4d4f';
  }
}

async function saveOctoSettings() {
  const data = {
    api_url: document.getElementById('octoApiUrl').value,
    max_profiles: parseInt(document.getElementById('octoMaxProfiles').value),
    launch_timeout: parseInt(document.getElementById('octoLaunchTimeout').value)
  };
  
  try {
    await api('/settings/octo', {
      method: 'PUT',
      body: JSON.stringify(data)
    });
    showSuccess('Octo Browser 配置已保存');
    state.editingOcto = false;
    loadSettings();
  } catch (error) {
    showError('保存失败: ' + error.message);
  }
}

async function saveVlmSettings() {
  const apiKey = document.getElementById('vlmApiKey').value;
  const data = {
    api_url: document.getElementById('vlmApiUrl').value,
    api_key: apiKey || state.settings.vlm?.api_key,
    model: document.getElementById('vlmModel').value
  };

  try {
    await api('/settings/vlm', {
      method: 'PUT',
      body: JSON.stringify(data)
    });
    showSuccess('VLM 配置已保存');
    state.editingVlm = false;
    loadSettings();
  } catch (error) {
    showError('保存失败: ' + error.message);
  }
}

async function saveLlmSettings() {
  const apiKey = document.getElementById('llmApiKey').value;
  const data = {
    api_url: document.getElementById('llmApiUrl').value,
    api_key: apiKey || state.settings.llm?.api_key,
    model: document.getElementById('llmModel').value
  };

  try {
    await api('/settings/llm', {
      method: 'PUT',
      body: JSON.stringify(data)
    });
    showSuccess('LLM 配置已保存');
    state.editingLlm = false;
    loadSettings();
  } catch (error) {
    showError('保存失败: ' + error.message);
  }
}

async function saveAppSettings() {
  const data = {
    http_port: parseInt(document.getElementById('appHttpPort').value),
    log_level: document.getElementById('appLogLevel').value,
    max_concurrent_browsers: parseInt(document.getElementById('appMaxConcurrent').value),
    browser_launch_delay: parseInt(document.getElementById('appLaunchDelay').value)
  };
  
  try {
    await api('/settings/app', {
      method: 'PUT',
      body: JSON.stringify(data)
    });
    showSuccess('应用设置已保存');
    state.editingApp = false;
    loadSettings();
  } catch (error) {
    showError('保存失败: ' + error.message);
  }
}

// ============== Browser Operations ==============

async function screenshotBrowser(browserId) {
  try {
    await api(`/browsers/${browserId}/screenshot`, { method: 'POST' });
    showSuccess('截图已保存');
  } catch (error) {
    showError('截图失败: ' + error.message);
  }
}

async function closeBrowser(browserId) {
  if (!confirm('确定要关闭此浏览器吗？')) return;
  
  try {
    await api(`/browsers/${browserId}/close`, { method: 'POST' });
    showSuccess('浏览器已关闭');
    const taskId = state.tasks.find(t => t.browsers?.some(b => b.id === browserId))?.id;
    if (taskId) loadTaskDetail(taskId);
  } catch (error) {
    showError('关闭浏览器失败: ' + error.message);
  }
}

// ============== Status ==============

function updateStatusIndicators() {
  const pythonStatus = document.getElementById('pythonStatus');
  const octoStatus = document.getElementById('octoStatus');
  const pythonStatusText = document.getElementById('pythonStatusText');

  if (pythonStatus) {
    if (state.backendConnecting) {
      pythonStatus.className = 'footer-status-dot connecting';
    } else {
      pythonStatus.className = 'footer-status-dot ' + (state.pythonConnected ? 'connected' : 'disconnected');
    }
  }
  if (pythonStatusText) {
    if (state.backendConnecting) {
      pythonStatusText.textContent = '后端启动中...';
    } else {
      pythonStatusText.textContent = state.pythonConnected ? '后端就绪' : '后端未连接';
    }
  }
  if (octoStatus) {
    octoStatus.className = 'footer-status-dot ' + (state.octoConnected ? 'connected' : 'disconnected');
  }
}

// ============== Theme Toggle ==============

function initTheme() {
  // 从本地存储加载主题设置
  const savedTheme = localStorage.getItem('survey-assistant-theme');
  if (savedTheme === 'dark') {
    state.darkMode = true;
    document.body.classList.add('dark-mode');
    updateThemeButton();
  }
}

function toggleTheme() {
  state.darkMode = !state.darkMode;
  if (state.darkMode) {
    document.body.classList.add('dark-mode');
    localStorage.setItem('survey-assistant-theme', 'dark');
  } else {
    document.body.classList.remove('dark-mode');
    localStorage.setItem('survey-assistant-theme', 'light');
  }
  updateThemeButton();
}

function updateThemeButton() {
  const themeIcon = document.getElementById('themeIcon');
  const themeText = document.getElementById('themeText');
  if (themeIcon && themeText) {
    if (state.darkMode) {
      themeIcon.textContent = '☀️';
      themeText.textContent = '亮色';
    } else {
      themeIcon.textContent = '🌙';
      themeText.textContent = '暗色';
    }
  }
}

// ============== Toast Notifications ==============

function showError(message) {
  showToast(message, 'error');
}

function showSuccess(message) {
  showToast(message, 'success');
}

function showToast(message, type = 'info') {
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  toast.style.cssText = `
    position: fixed;
    top: 80px;
    right: 24px;
    padding: 12px 24px;
    border-radius: 4px;
    background: ${type === 'error' ? '#ff4d4f' : type === 'success' ? '#52c41a' : '#1890ff'};
    color: white;
    z-index: 10000;
    animation: slideIn 0.3s ease;
  `;
  
  document.body.appendChild(toast);
  
  setTimeout(() => {
    toast.style.animation = 'slideOut 0.3s ease';
    setTimeout(() => toast.remove(), 300);
  }, 3000);
}

// CSS animations
const style = document.createElement('style');
style.textContent = `
  @keyframes slideIn {
    from { transform: translateX(100%); opacity: 0; }
    to { transform: translateX(0); opacity: 1; }
  }
  @keyframes slideOut {
    from { transform: translateX(0); opacity: 1; }
    to { transform: translateX(100%); opacity: 0; }
  }
`;
document.head.appendChild(style);

// ============== Initialization ==============

// 等待后端就绪
async function waitForBackend(maxWait = 60000, interval = 500) {
  const startTime = Date.now();
  while (Date.now() - startTime < maxWait) {
    try {
      const response = await api('/health');
      state.octoConnected = response.data.octo_connected;
      state.pythonConnected = true;
      state.backendConnecting = false;
      updateStatusIndicators();
      return true;
    } catch {
      // 后端还未就绪，继续等待
      await new Promise(r => setTimeout(r, interval));
    }
  }
  state.backendConnecting = false;
  state.pythonConnected = false;
  updateStatusIndicators();
  return false;
}

async function init() {
  // 初始化主题
  initTheme();

  // Setup navigation
  document.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', (e) => {
      e.preventDefault();
      navigateTo(item.dataset.page);
    });
  });

  // 先渲染页面框架（不加载数据）
  renderInitialPage();
  
  // 等待后端就绪后再加载数据
  const backendReady = await waitForBackend();
  
  if (backendReady) {
    // 后端就绪后加载实际数据
    navigateTo('tasks');
  } else {
    showError('后端服务启动失败，请检查日志');
  }
  
  // 定期轮询后端状态
  setInterval(async () => {
    try {
      const response = await api('/health');
      state.octoConnected = response.data.octo_connected;
      state.pythonConnected = true;
    } catch {
      state.pythonConnected = false;
    }
    updateStatusIndicators();
  }, 10000);
}

// ============== License Page ==============

function renderLicensePage() {
  return `
    <div class="license-container">
      <div class="license-card">
        <h1 class="license-title">🔐 授权激活</h1>
        <p class="license-subtitle">新用户可享受 3 天免费试用期</p>
        
        <div id="licenseStatus">
          <div class="license-status trial">
            <div class="license-status-icon">⏳</div>
            <div class="license-status-title">正在检查授权状态...</div>
            <div class="license-status-desc">请稍候</div>
          </div>
        </div>

        <div class="license-qr-section">
          <img src="qr.jpg" alt="支付二维码" class="license-qr">
        </div>

        <div class="license-contact">
          <div class="license-contact-text">
            📱 扫码支付后，联系微信：<strong>fhai78988</strong> 获取授权码
          </div>
          <div style="margin-top: 8px; font-size: 12px; color: #666;">
            备注：<strong>sa 30天/90天/365天</strong>
          </div>
        </div>

        <div class="license-pricing">
          <div class="pricing-card">
            <div class="pricing-days">30天卡</div>
            <div class="pricing-price">¥68</div>
          </div>
          <div class="pricing-card">
            <div class="pricing-days">90天卡</div>
            <div class="pricing-price">¥168</div>
          </div>
          <div class="pricing-card">
            <div class="pricing-days">年卡</div>
            <div class="pricing-price">¥388</div>
          </div>
        </div>

        <div class="license-input-section">
          <input type="text" 
                 id="licenseKeyInput" 
                 class="license-input" 
                 placeholder="请输入授权码 (如: trial_XXXXXXXXXXXX)"
                 maxlength="100">
          <button class="btn btn-primary license-btn" onclick="activateLicense()">
            立即激活
          </button>
        </div>
      </div>

      <div class="license-card" id="licenseDetails" style="display: none;">
        <h3 class="card-title">授权详情</h3>
        <div class="license-info-grid">
          <div class="license-info-item">
            <div class="license-info-label">机器码</div>
            <div class="license-info-value" id="machineId">-</div>
          </div>
          <div class="license-info-item">
            <div class="license-info-label">授权类型</div>
            <div class="license-info-value" id="licenseType">-</div>
          </div>
          <div class="license-info-item">
            <div class="license-info-label">过期时间</div>
            <div class="license-info-value" id="expireAt">-</div>
          </div>
          <div class="license-info-item">
            <div class="license-info-label">剩余天数</div>
            <div class="license-info-value" id="daysRemaining">-</div>
          </div>
        </div>
      </div>
    </div>
  `;
}

async function loadLicenseInfo() {
  try {
    const response = await api('/license/info');
    // API 直接返回数据，不需要解包
    state.licenseInfo = response;
    state.licenseChecked = true;
    updateLicenseUI();
  } catch (error) {
    console.error('加载授权信息失败:', error);
    showLicenseStatus('error', '加载失败', '无法获取授权信息，请检查网络连接');
  }
}

function updateLicenseUI() {
  const info = state.licenseInfo;
  if (!info) return;

  if (info.is_activated) {
    if (info.is_expired) {
      showLicenseStatus('expired', '授权已过期', '请购买新的授权码继续使用');
    } else {
      showLicenseStatus('activated', '授权有效', `剩余 ${info.days_remaining} 天`);
    }
    
    // 显示详情
    document.getElementById('licenseDetails').style.display = 'block';
    document.getElementById('machineId').textContent = info.machine_id || '-';
    document.getElementById('licenseType').textContent = getLicenseTypeText(info.license_type);
    document.getElementById('expireAt').textContent = formatDateTime(info.expire_at);
    document.getElementById('daysRemaining').textContent = info.days_remaining !== null ? `${info.days_remaining} 天` : '-';
  } else {
    showLicenseStatus('trial', '试用期', '新用户可享受 3 天免费试用期');
    document.getElementById('licenseDetails').style.display = 'none';
  }
}

function showLicenseStatus(status, title, desc) {
  const statusEl = document.getElementById('licenseStatus');
  const icons = {
    activated: '✅',
    trial: '🎁',
    expired: '⚠️',
    error: '❌'
  };
  
  statusEl.innerHTML = `
    <div class="license-status ${status === 'activated' ? 'activated' : status === 'trial' ? 'trial' : 'trial'}">
      <div class="license-status-icon">${icons[status] || '⏳'}</div>
      <div class="license-status-title">${title}</div>
      <div class="license-status-desc">${desc}</div>
    </div>
  `;
}

function getLicenseTypeText(type) {
  const types = {
    'trial': '试用卡',
    'monthly': '月卡',
    'quarterly': '季度卡',
    'yearly': '年卡',
    'lifetime': '终身卡'
  };
  return types[type] || type || '-';
}

async function activateLicense() {
  const input = document.getElementById('licenseKeyInput');
  const key = input.value.trim();
  
  if (!key) {
    showError('请输入授权码');
    return;
  }
  
  // 构建请求数据
  const requestData = {
    license_key: key,
    client_version: '1.0.0'
  };
  
  // 在控制台显示提交的授权数据
  console.log('=== 授权激活请求 ===');
  console.log('请求URL:', `${API_BASE}/license/activate`);
  console.log('请求数据:', JSON.stringify(requestData, null, 2));
  console.log('授权码长度:', key.length);
  console.log('授权码格式检查:');
  console.log('  - 包含下划线:', key.includes('_'));
  console.log('  - 分割后部分数:', key.split('_').length);
  console.log('  - 各部分:', key.split('_'));
  
  try {
    const response = await api('/license/activate', {
      method: 'POST',
      body: JSON.stringify(requestData)
    });
    
    // 在控制台显示响应数据
    console.log('=== 授权激活响应 ===');
    console.log('完整响应:', JSON.stringify(response, null, 2));
    console.log('success:', response.success);
    console.log('error:', response.error);
    
    if (response.success) {
      showSuccess('激活成功！');
      input.value = '';
      // 刷新授权信息
      await loadLicenseInfo();
    } else {
      showError('激活失败: ' + (response.error || '未知错误'));
    }
  } catch (error) {
    console.error('激活请求异常:', error);
    showError('激活失败: ' + error.message);
  }
}

// Start
document.addEventListener('DOMContentLoaded', init);
