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
          <TasksView v-if="currentPage === 'tasks'" />
          <ProxiesView v-else-if="currentPage === 'proxies'" />
          <SettingsView v-else-if="currentPage === 'settings'" />
          <LicenseView v-else-if="currentPage === 'license'" />
        </template>
      </el-main>

      <el-footer class="footer" height="40px">
        <div class="footer-status">
          <span class="footer-status-dot" :class="{ connecting: backendConnecting, connected: pythonConnected && !backendConnecting, disconnected: !pythonConnected && !backendConnecting }"></span>
          <span class="footer-status-text">{{ backendConnecting ? '后端启动中...' : (pythonConnected ? '后端就绪' : '后端未连接') }}</span>
        </div>
      </el-footer>
    </el-container>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { waitForBackend, api } from './utils/api.js'
import TasksView from './views/TasksView.vue'
import ProxiesView from './views/ProxiesView.vue'
import SettingsView from './views/SettingsView.vue'
import LicenseView from './views/LicenseView.vue'

const currentPage = ref('tasks')
const activeMenu = ref('tasks')
const backendConnecting = ref(true)
const pythonConnected = ref(false)
const octoConnected = ref(false)

const handleMenuSelect = (index) => {
  currentPage.value = index
  activeMenu.value = index
}

onMounted(async () => {
  const backendReady = await waitForBackend()
  backendConnecting.value = false
  pythonConnected.value = backendReady
  if (!backendReady) {
    ElMessage.error('后端服务启动失败，请检查日志')
  }

  setInterval(async () => {
    try {
      const response = await api('/health')
      octoConnected.value = response.data?.octo_connected || false
      pythonConnected.value = true
    } catch {
      pythonConnected.value = false
    }
  }, 10000)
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
