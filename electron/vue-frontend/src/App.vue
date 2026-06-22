<template>
  <div class="app-container">
    <el-aside width="200px" class="sidebar">
      <div class="sidebar-header">
        <span>Survey Assistant</span>
        <el-icon class="theme-toggle" @click="toggleTheme" :title="isDarkMode ? '切换到亮色模式' : '切换到暗色模式'">
          <Moon v-if="!isDarkMode" />
          <Sunny v-else />
        </el-icon>
      </div>
      <el-menu
        :default-active="activeMenu"
        class="sidebar-menu"
        background-color="#001529"
        text-color="#fff"
        active-text-color="#fff"
        @select="handleMenuSelect"
      >
        <el-menu-item index="tasks">
          <el-icon><Document /></el-icon>
          <span>任务管理</span>
        </el-menu-item>
        <el-menu-item index="proxies">
          <el-icon><Connection /></el-icon>
          <span>代理管理</span>
        </el-menu-item>
        <el-menu-item index="settings">
          <el-icon><Setting /></el-icon>
          <span>系统配置</span>
        </el-menu-item>
        
        <el-menu-item index="help">
          <el-icon><QuestionFilled /></el-icon>
          <span>使用帮助</span>
        </el-menu-item>

        <el-menu-item index="license">
          <el-icon><Key /></el-icon>
          <span>授权管理</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container class="main-container">
      <el-main>
        <div v-if="backendConnecting" class="loading-container">
          <el-result icon="info" title="正在连接后端服务..." sub-title="请稍候">
            <template #icon>
              <el-icon class="is-loading" :size="64"><Loading /></el-icon>
            </template>
          </el-result>
        </div>
        <template v-else>
          <TasksView v-if="currentPage === 'tasks'" @navigate="handleNavigate" @automation-change="onAutomationStateChange" />
          <ProxiesView v-else-if="currentPage === 'proxies'" />
          <SettingsView v-else-if="currentPage === 'settings'" />
          <LicenseView v-else-if="currentPage === 'license'" />
          <HelpView v-else-if="currentPage === 'help'" />
        </template>
      </el-main>

      <el-footer class="footer" height="40px">
        <div class="footer-status">
          <span class="footer-status-dot" :class="{ connecting: backendConnecting, connected: pythonConnected && !backendConnecting, disconnected: !pythonConnected && !backendConnecting }"></span>
          <span class="footer-status-text">{{ backendConnecting ? '后端启动中...' : (pythonConnected ? '后端就绪' : '后端未连接') }}</span>
        </div>
      </el-footer>
    </el-container>

    <!-- 全局人工介入弹窗（最高层级） -->
    <HumanIntervention
      v-model="showGlobalIntervention"
      :intervention="globalIntervention"
      @resume="onGlobalHumanResume"
      @skip="onGlobalHumanSkip"
      @abort="onGlobalHumanAbort"
    />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Document, Connection, Setting, Key, QuestionFilled, Loading, Sunny, Moon } from '@element-plus/icons-vue'
import { waitForBackend, api, getPendingInterventions, humanCallback, stopAutomation } from './utils/api.js'
import TasksView from './views/TasksView.vue'
import ProxiesView from './views/ProxiesView.vue'
import SettingsView from './views/SettingsView.vue'
import LicenseView from './views/LicenseView.vue'
import HelpView from './views/HelpView.vue'
import HumanIntervention from './views/HumanIntervention.vue'

const currentPage = ref('tasks')
const activeMenu = ref('tasks')
const backendConnecting = ref(true)
const pythonConnected = ref(false)

// 明暗模式
const isDarkMode = ref(false)

const toggleTheme = () => {
  isDarkMode.value = !isDarkMode.value
  applyTheme()
  localStorage.setItem('theme', isDarkMode.value ? 'dark' : 'light')
}

const applyTheme = () => {
  if (isDarkMode.value) {
    document.documentElement.classList.add('dark')
  } else {
    document.documentElement.classList.remove('dark')
  }
}
// 全局人工介入弹窗
const showGlobalIntervention = ref(false)
const globalIntervention = ref(null)

const handleMenuSelect = (index) => {
  currentPage.value = index
  activeMenu.value = index
}

const handleNavigate = (page) => {
  currentPage.value = page
  activeMenu.value = page
}

const onGlobalHumanResume = async (intervention) => {
  try {
    await humanCallback(intervention.task_id, intervention.id, 'resume')
    ElMessage.success('已恢复自动化')
  } catch (error) {
    ElMessage.error('操作失败: ' + error.message)
  }
}

const onGlobalHumanSkip = async (intervention) => {
  try {
    await humanCallback(intervention.task_id, intervention.id, 'skip_page')
    ElMessage.info('已跳过当前页')
  } catch (error) {
    ElMessage.error('操作失败: ' + error.message)
  }
}

const onGlobalHumanAbort = async (intervention) => {
  try {
    await stopAutomation(intervention.task_id)
    await humanCallback(intervention.task_id, intervention.id, 'abort')
    ElMessage.warning('任务已中止')
  } catch (error) {
    ElMessage.error('操作失败: ' + error.message)
  }
}

// 全局轮询：检查人工介入请求
let humanPollTimer = null
let healthCheckTimer = null

// 检查是否有运行中的自动化窗口
const hasRunningAutomation = async () => {
  try {
    const res = await api('/tasks')
    if (res.success && res.data) {
      return res.data.some(task => task.running_windows > 0)
    }
  } catch {
    // 忽略错误
  }
  return false
}

const startHumanPoll = async () => {
  // 如果已经在轮询中，不需要重新启动
  if (humanPollTimer) {
    return
  }
  
  // 检查是否有运行中的自动化窗口
  if (!await hasRunningAutomation()) {
    return
  }
  
  stopHumanPoll()
  humanPollTimer = setInterval(async () => {
    try {
      const res = await getPendingInterventions()
      if (res.success && res.data?.pending?.length > 0) {
        const iv = res.data.pending[0]
        globalIntervention.value = iv
        showGlobalIntervention.value = true
      } else if (res.success && (!res.data?.pending || res.data.pending.length === 0)) {
        // 如果没有待处理的人工介入请求，检查是否还有运行中的窗口
        if (!await hasRunningAutomation()) {
          stopHumanPoll() // 停止轮询
        }
      }
    } catch {
      // 忽略轮询错误
    }
  }, 5000)
}

const stopHumanPoll = () => {
  if (humanPollTimer) {
    clearInterval(humanPollTimer)
    humanPollTimer = null
  }
}

// 当从任务详情页面返回时，通知 App 开始/停止轮询
const onAutomationStateChange = (hasRunning) => {
  if (hasRunning) {
    startHumanPoll()
  } else {
    stopHumanPoll()
  }
}

onMounted(async () => {
  // 恢复保存的主题
  const savedTheme = localStorage.getItem('theme')
  if (savedTheme === 'dark') {
    isDarkMode.value = true
    applyTheme()
  }

  const backendReady = await waitForBackend()
  backendConnecting.value = false
  pythonConnected.value = backendReady
  if (!backendReady) {
    ElMessage.error('后端服务启动失败，请检查日志')
  }

  healthCheckTimer = setInterval(async () => {
    try {
      const response = await api('/health')
      pythonConnected.value = true
    } catch {
      pythonConnected.value = false
    }
  }, 30000)

  // 初始检查：只有有运行中窗口时才启动轮询
  startHumanPoll()
})

onUnmounted(() => {
  stopHumanPoll()
  if (healthCheckTimer) {
    clearInterval(healthCheckTimer)
    healthCheckTimer = null
  }
})
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

:root {
  --bg-primary: #ffffff;
  --bg-secondary: #f0f2f5;
  --bg-sidebar: #001529;
  --text-primary: #333333;
  --text-secondary: #666666;
  --border-color: #e8e8e8;
  --menu-bg: #001529;
  --menu-text: #fff;
  --menu-hover: rgba(255,255,255,0.05);
  --menu-active: #1890ff;
}

.dark {
  --bg-primary: #1a1a1a;
  --bg-secondary: #141414;
  --bg-sidebar: #000000;
  --text-primary: #e8e8e8;
  --text-secondary: #a0a0a0;
  --border-color: #303030;
  --menu-bg: #000000;
  --menu-text: #e8e8e8;
  --menu-hover: rgba(255,255,255,0.1);
  --menu-active: #1890ff;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
}

body,
html {
  background: var(--bg-secondary);
  color: var(--text-primary);
  transition: background-color 0.3s, color 0.3s;
}

body.dark,
.dark {
  background: var(--bg-secondary);
  color: var(--text-primary);
}

.app-container {
  display: flex;
  height: 100vh;
}

.sidebar {
  background: var(--bg-sidebar);
  flex-shrink: 0;
}

.sidebar-header {
  padding: 16px;
  font-size: 18px;
  font-weight: bold;
  color: var(--menu-text);
  border-bottom: 1px solid rgba(255,255,255,0.1);
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.theme-toggle {
  cursor: pointer;
  color: var(--menu-text);
  font-size: 18px;
  padding: 4px;
  border-radius: 4px;
  transition: background-color 0.3s;
}

.theme-toggle:hover {
  background: var(--menu-hover);
}

.sidebar-menu {
  border-right: none;
  background: var(--menu-bg);
}

.sidebar-menu .el-menu-item {
  height: 50px;
  line-height: 50px;
  color: var(--menu-text);
}

.sidebar-menu .el-menu-item:hover {
  background: var(--menu-hover);
}

.sidebar-menu .el-menu-item.is-active {
  background: var(--menu-active) !important;
  color: #fff;
}

.main-container {
  flex: 1;
  background: var(--bg-secondary);
  display: flex;
  flex-direction: column;
}

.loading-container {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100%;
}

.footer {
  background: var(--bg-primary);
  border-top: 1px solid var(--border-color);
  display: flex;
  align-items: center;
  padding: 0 24px;
}

.footer-status {
  display: flex;
  align-items: center;
  gap: 8px;
}

.footer-status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.footer-status-dot.connecting {
  background: #faad14;
  animation: pulse 1.5s infinite;
}

.footer-status-dot.connected {
  background: #52c41a;
}

.footer-status-dot.disconnected {
  background: #ff4d4f;
}

.footer-status-text {
  font-size: 14px;
  color: var(--text-secondary);
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

/* 暗色模式下 Element Plus 覆盖 */
.dark .el-menu {
  background: var(--menu-bg) !important;
}

.dark .el-table {
  background: var(--bg-primary);
  color: var(--text-primary);
}

.dark .el-table th {
  background: var(--bg-secondary) !important;
  color: var(--text-primary);
}

.dark .el-table tr {
  background: var(--bg-primary);
  color: var(--text-primary);
}

.dark .el-table--striped .el-table__body tr.el-table__row--striped td {
  background: var(--bg-secondary);
}

.dark .el-card {
  background: var(--bg-primary);
  color: var(--text-primary);
}

.dark .el-input__wrapper {
  background: var(--bg-primary);
}

.dark .el-input__inner {
  color: var(--text-primary);
}

.dark .el-select__wrapper {
  background: var(--bg-primary);
}

.dark .el-dialog {
  background: var(--bg-primary);
  color: var(--text-primary);
}

.dark .el-form-item__label {
  color: var(--text-primary);
}

.dark .el-message-box {
  background: var(--bg-primary);
  color: var(--text-primary);
}

/* 消息提示 */
.dark .el-message {
  background: var(--bg-primary);
  border-color: var(--border-color);
}

.dark .el-message__content {
  color: var(--text-primary);
}

.dark .el-dropdown-menu {
  background: var(--bg-primary);
}

.dark .el-dropdown-menu__item {
  color: var(--text-primary);
}

.dark .el-tag {
  color: var(--text-primary);
}

.dark .el-tag.el-tag--primary {
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-5);
  color: var(--el-color-primary-light-3);
}

.dark .el-tag.el-tag--success {
  background: var(--el-color-success-light-9);
  border-color: var(--el-color-success-light-5);
  color: var(--el-color-success-light-3);
}

.dark .el-tag.el-tag--warning {
  background: var(--el-color-warning-light-9);
  border-color: var(--el-color-warning-light-5);
  color: var(--el-color-warning-light-3);
}

.dark .el-tag.el-tag--danger {
  background: var(--el-color-danger-light-9);
  border-color: var(--el-color-danger-light-5);
  color: var(--el-color-danger-light-3);
}

.dark .el-tag.el-tag--info {
  background: var(--el-color-info-light-9);
  border-color: var(--el-color-info-light-5);
  color: var(--el-color-info-light-3);
}

.dark .el-button--primary {
  background: var(--menu-active);
  border-color: var(--menu-active);
}

.dark .el-pagination {
  color: var(--text-primary);
}

.dark .el-pager li {
  background: var(--bg-primary);
  color: var(--text-primary);
}

.dark .el-pager li.is-active {
  background: var(--menu-active);
  color: #fff;
}

.dark .el-empty__description {
  color: var(--text-secondary);
}

.dark .el-result__title {
  color: var(--text-primary);
}

.dark .el-result__subtitle {
  color: var(--text-secondary);
}

/* ================= 暗色模式补充样式 ================= */

/* 表格文字颜色 */
.dark .el-table td {
  color: var(--text-primary);
  background: var(--bg-primary);
  border-color: var(--border-color);
}

.dark .el-table--striped .el-table__body tr.el-table__row--striped td {
  background: var(--bg-secondary);
}

.dark .el-table tr:hover > td {
  background: var(--bg-secondary) !important;
}

.dark .el-table .el-table__cell {
  background: transparent;
}

/* 表格内嵌文字 */
.dark .el-table .cell {
  color: var(--text-primary);
}

/* 空状态 / 加载 */
.dark .el-loading-mask {
  background-color: rgba(0, 0, 0, 0.65);
}

.dark .el-loading-spinner .circular {
  stroke: var(--text-primary);
}

/* 表单描述列表 */
.dark .el-descriptions__label,
.dark .el-descriptions__content {
  color: var(--text-primary);
}

.dark .el-descriptions__cell {
  background: var(--bg-primary) !important;
}

.dark .el-descriptions__label.is-bordered-label {
  background: var(--bg-secondary) !important;
  color: var(--text-primary);
}

.dark .el-descriptions__content.is-bordered-content {
  background: var(--bg-primary) !important;
  color: var(--text-primary);
}

.dark .el-descriptions__label:not(.is-bordered-label) {
  color: var(--text-secondary);
}

/* 折叠面板 */
.dark .el-collapse {
  background: var(--bg-primary);
  border-color: var(--border-color);
}

.dark .el-collapse-item__header {
  background: var(--bg-primary);
  color: var(--text-primary);
  border-color: var(--border-color);
}

.dark .el-collapse-item__wrap {
  background: var(--bg-primary);
  border-color: var(--border-color);
}

.dark .el-collapse-item__content {
  color: var(--text-primary);
}

/* 提示框 / Alert */
.dark .el-alert {
  background: var(--bg-secondary);
  color: var(--text-primary);
}

.dark .el-alert__title {
  color: var(--text-primary);
}

.dark .el-alert__description {
  color: var(--text-regular);
}

/* 时间线 */
.dark .el-timeline {
  color: var(--text-primary);
}

.dark .el-timeline-item__content {
  color: var(--text-primary);
}

.dark .el-timeline-item__node--normal {
  background: var(--bg-primary);
}

.dark .el-timeline-item__wrapper {
  color: var(--text-primary);
}

.dark .el-timeline-item__timestamp {
  color: var(--text-secondary);
}

/* 链接 / 文字按钮 */
.dark .el-link.el-link--default {
  color: var(--text-primary);
}

.dark .el-link.el-link--default:hover {
  color: var(--menu-active);
}

.dark .el-link.el-link--primary {
  color: var(--el-color-primary-light-3);
}

.dark .el-link.el-link--primary:hover {
  color: var(--el-color-primary-light-5);
}

.dark .el-button.is-text,
.dark .el-button.is-link {
  color: var(--menu-active);
}

.dark .el-button--primary.is-link,
.dark .el-button--primary.is-text {
  color: var(--el-color-primary-light-3);
}

.dark .el-button--primary.is-link:hover,
.dark .el-button--primary.is-text:hover {
  color: var(--el-color-primary-light-5);
}

/* Plain 按钮 */
.dark .el-button--primary.is-plain {
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-5);
  color: var(--el-color-primary-light-3);
}

.dark .el-button--primary.is-plain:hover {
  background: var(--el-color-primary-light-8);
  border-color: var(--el-color-primary-light-4);
  color: var(--el-color-primary-light-2);
}

.dark .el-button--danger.is-plain {
  background: var(--el-color-danger-light-9);
  border-color: var(--el-color-danger-light-5);
  color: var(--el-color-danger-light-3);
}

.dark .el-button--danger.is-plain:hover {
  background: var(--el-color-danger-light-8);
  border-color: var(--el-color-danger-light-4);
  color: var(--el-color-danger-light-2);
}

.dark .el-button--success.is-plain {
  background: var(--el-color-success-light-9);
  border-color: var(--el-color-success-light-5);
  color: var(--el-color-success-light-3);
}

.dark .el-button--success.is-plain:hover {
  background: var(--el-color-success-light-8);
  border-color: var(--el-color-success-light-4);
  color: var(--el-color-success-light-2);
}

.dark .el-button--warning.is-plain {
  background: var(--el-color-warning-light-9);
  border-color: var(--el-color-warning-light-5);
  color: var(--el-color-warning-light-3);
}

.dark .el-button--warning.is-plain:hover {
  background: var(--el-color-warning-light-8);
  border-color: var(--el-color-warning-light-4);
  color: var(--el-color-warning-light-2);
}

/* 步骤条 */
.dark .el-steps__title {
  color: var(--text-primary);
}

.dark .el-steps__description {
  color: var(--text-secondary);
}

.dark .el-step__head.is-process {
  color: var(--menu-active);
  border-color: var(--menu-active);
}

/* 滚动条 */
.dark ::-webkit-scrollbar {
  width: 8px;
  height: 8px;
}

.dark ::-webkit-scrollbar-track {
  background: var(--bg-secondary);
}

.dark ::-webkit-scrollbar-thumb {
  background: var(--border-color);
  border-radius: 4px;
}

.dark ::-webkit-scrollbar-thumb:hover {
  background: var(--text-secondary);
}

/* 分页 */
.dark .el-pagination .btn-prev,
.dark .el-pagination .btn-next {
  background: var(--bg-primary);
  color: var(--text-primary);
}

.dark .el-pagination .el-pagination__total,
.dark .el-pagination .el-pagination__jump {
  color: var(--text-primary);
}

/* 复选框 / 单选 */
.dark .el-checkbox__label,
.dark .el-radio__label {
  color: var(--text-primary);
}

/* 头像 / 文字 */
.dark .el-text,
.dark .el-text--primary {
  color: var(--text-primary);
}

/* 文本域 */
.dark .el-textarea__inner {
  background: var(--bg-primary);
  color: var(--text-primary);
  border-color: var(--border-color);
}

/* Switch 关闭状态文字色 */
.dark .el-switch__core {
  border-color: var(--border-color);
}

/* Tabs */
.dark .el-tabs__item {
  color: var(--text-secondary);
}

.dark .el-tabs__item.is-active {
  color: var(--menu-active);
}

.dark .el-tabs__active-bar {
  background-color: var(--menu-active);
}

.dark .el-tabs--card > .el-tabs__header .el-tabs__item {
  background: var(--bg-secondary);
  border-color: var(--border-color);
  color: var(--text-primary);
}

.dark .el-tabs--card > .el-tabs__header .el-tabs__item.is-active {
  background: var(--bg-primary);
  color: var(--menu-active);
  border-color: var(--border-color);
}

/* 数字输入框 */
.dark .el-input-number .el-input__wrapper {
  background: var(--bg-primary);
}

.dark .el-input-number .el-input__inner {
  color: var(--text-primary);
}

.dark .el-input-number__decrease,
.dark .el-input-number__increase {
  background: var(--bg-secondary);
  color: var(--text-primary);
}

/* 选择器 */
.dark .el-select-dropdown {
  background: var(--bg-primary);
  border-color: var(--border-color);
}

.dark .el-select-dropdown__item {
  color: var(--text-primary);
}

.dark .el-select-dropdown__item.hover,
.dark .el-select-dropdown__item:hover {
  background: var(--bg-secondary);
}

.dark .el-select-dropdown__item.selected {
  color: var(--menu-active);
  font-weight: 600;
}

/* 时间选择器 */
.dark .el-date-table td {
  color: var(--text-primary);
}

.dark .el-date-table td.available:hover {
  color: var(--menu-active);
}

/* 抽屉 */
.dark .el-drawer {
  background: var(--bg-primary);
  color: var(--text-primary);
}

.dark .el-drawer__header {
  color: var(--text-primary);
  border-color: var(--border-color);
}

.dark .el-drawer__body {
  background: var(--bg-primary);
  color: var(--text-primary);
}

/* 分割线 */
.dark .el-divider {
  border-color: var(--border-color);
}

.dark .el-divider__text {
  background: var(--bg-primary);
  color: var(--text-primary);
}
</style>
