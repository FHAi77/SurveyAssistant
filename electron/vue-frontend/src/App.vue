<template>
  <div class="app-container">
    <el-aside width="200px" class="sidebar">
      <div class="sidebar-header">Survey Assistant</div>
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
import { ref, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Document, Operation, Connection, Setting, Key, QuestionFilled, Loading } from '@element-plus/icons-vue'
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

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
}

.app-container {
  display: flex;
  height: 100vh;
}

.sidebar {
  background: #001529;
  flex-shrink: 0;
}

.sidebar-header {
  padding: 16px;
  font-size: 18px;
  font-weight: bold;
  color: #fff;
  border-bottom: 1px solid rgba(255,255,255,0.1);
}

.sidebar-menu {
  border-right: none;
  background: #001529;
}

.sidebar-menu .el-menu-item {
  height: 50px;
  line-height: 50px;
  color: #fff;
}

.sidebar-menu .el-menu-item:hover {
  background: rgba(255,255,255,0.05);
}

.sidebar-menu .el-menu-item.is-active {
  background: #1890ff !important;
  color: #fff;
}

.main-container {
  flex: 1;
  background: #f0f2f5;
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
  background: #fff;
  border-top: 1px solid #e8e8e8;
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
  color: #666;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}
</style>
