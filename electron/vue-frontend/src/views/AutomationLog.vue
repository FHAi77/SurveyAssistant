<template>
  <div class="automation-log-page">
    <div class="page-header">
      <h2 class="page-title">自动化日志</h2>
      <el-button @click="refresh" :loading="loading">
        <el-icon><Refresh /></el-icon>刷新
      </el-button>
    </div>

    <!-- 筛选栏 -->
    <el-card class="filter-card">
      <el-form :inline="true" :model="filterForm">
        <el-form-item label="任务">
          <el-select v-model="filterForm.taskId" placeholder="全部任务" clearable style="width:200px" @change="loadSessions">
            <el-option v-for="t in tasks" :key="t.id" :label="t.name" :value="t.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filterForm.status" placeholder="全部状态" clearable style="width:150px" @change="loadSessions">
            <el-option label="运行中" value="running" />
            <el-option label="已完成" value="completed" />
            <el-option label="失败" value="failed" />
            <el-option label="暂停" value="paused" />
          </el-select>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 会话列表 -->
    <el-card>
      <el-table :data="sessions" v-loading="loading" stripe>
        <el-table-column prop="session_id" label="会话 ID" width="140" show-overflow-tooltip />
        <el-table-column prop="task_id" label="任务 ID" width="90" />
        <el-table-column prop="slot_id" label="窗口槽位" width="120" show-overflow-tooltip />
        <el-table-column prop="run_id" label="批次 ID" width="140" show-overflow-tooltip />
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="getAutomationStatusType(row.status)" size="small">
              {{ getAutomationStatusText(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="started_at" label="开始时间" width="180">
          <template #default="{ row }">{{ formatDateTime(row.started_at) }}</template>
        </el-table-column>
        <el-table-column prop="ended_at" label="结束时间" width="180">
          <template #default="{ row }">{{ formatDateTime(row.ended_at) || '-' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="120" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="viewSteps(row)">查看步骤</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && sessions.length === 0" description="暂无自动化会话" />
    </el-card>

    <!-- 步骤详情抽屉 -->
    <el-drawer v-model="showStepsDrawer" title="自动化步骤详情" size="70%" direction="rtl">
      <div v-if="currentSession" class="session-summary">
        <el-descriptions :column="3" border size="small">
          <el-descriptions-item label="会话 ID">{{ currentSession.session_id }}</el-descriptions-item>
          <el-descriptions-item label="任务">{{ currentSession.task_id }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="getAutomationStatusType(currentSession.status)" size="small">
              {{ getAutomationStatusText(currentSession.status) }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="开始时间">{{ formatDateTime(currentSession.started_at) }}</el-descriptions-item>
          <el-descriptions-item label="结束时间">{{ formatDateTime(currentSession.ended_at) || '-' }}</el-descriptions-item>
        </el-descriptions>
      </div>

      <el-timeline v-if="steps.length > 0" class="steps-timeline">
        <el-timeline-item
          v-for="(step, i) in steps"
          :key="i"
          :type="stepIconType(step.state)"
          :hollow="step.state === 'waiting'"
        >
          <div class="step-item">
            <div class="step-header">
              <span class="step-index">#{{ step.step_index }}</span>
              <el-tag size="small" :type="stepStateType(step.state)">{{ step.state }}</el-tag>
              <span class="step-time">{{ formatDateTime(step.created_at) }}</span>
            </div>

            <!-- 截图 — 仅允许本地文件路径和数据 URI，防止 XSS -->
            <div v-if="step.image_path" class="step-screenshot">
              <el-image
                v-if="isSafeImageUrl(step.image_path)"
                :src="step.image_path"
                fit="contain"
                :preview-src-list="[step.image_path]"
                class="step-image"
                @error="() => {}"
              />
            </div>

            <!-- LLM 输出 -->
            <div v-if="step.llm_json" class="step-detail">
              <p class="step-detail-label">LLM 输出：</p>
              <pre class="step-json">{{ formatJson(step.llm_json) }}</pre>
            </div>

            <!-- 执行动作 -->
            <div v-if="step.actions_json" class="step-detail">
              <p class="step-detail-label">执行动作：</p>
              <pre class="step-json">{{ formatJson(step.actions_json) }}</pre>
            </div>

            <!-- 执行结果 -->
            <div v-if="step.result_json" class="step-detail">
              <p class="step-detail-label">执行结果：</p>
              <pre class="step-json">{{ formatJson(step.result_json) }}</pre>
            </div>
          </div>
        </el-timeline-item>
      </el-timeline>
      <el-empty v-else description="暂无步骤记录" />
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { api, formatDateTime, getAutomationStatusText, getAutomationStatusType } from '../utils/api.js'

const loading = ref(false)
const sessions = ref([])
const tasks = ref([])
const filterForm = ref({ taskId: null, status: '' })

const showStepsDrawer = ref(false)
const currentSession = ref(null)
const steps = ref([])

const loadSessions = async () => {
  loading.value = true
  try {
    const response = await api('/automation/sessions', { method: 'GET' }).catch(() => ({ data: { sessions: [] } }))
    let all = response.data?.sessions || []
    if (filterForm.value.taskId) {
      all = all.filter(s => s.task_id === filterForm.value.taskId)
    }
    if (filterForm.value.status) {
      all = all.filter(s => s.status === filterForm.value.status)
    }
    sessions.value = all
  } catch {
    sessions.value = []
  } finally {
    loading.value = false
  }
}

const loadTasks = async () => {
  try {
    const response = await api('/tasks')
    tasks.value = response.data?.items || []
  } catch {
    tasks.value = []
  }
}

const viewSteps = async (session) => {
  currentSession.value = session
  steps.value = []
  showStepsDrawer.value = true
  try {
    const response = await api(`/automation/sessions/${session.session_id}/steps`).catch(() => ({ data: { steps: [] } }))
    steps.value = response.data?.steps || []
  } catch {
    steps.value = []
  }
}

const refresh = () => {
  loadSessions()
}

const stepStateType = (state) => {
  const map = { screenshot: 'info', vision: 'primary', answer: 'warning', automation: 'success', waiting: 'default' }
  return map[state] || 'info'
}

const stepIconType = (state) => {
  const map = { screenshot: 'info', vision: 'primary', answer: 'warning', automation: 'success', waiting: 'default' }
  return map[state] || 'info'
}

// 仅允许本地文件路径（服务端写入）和数据 URI，防止 XSS
const isSafeImageUrl = (url) => {
  if (!url) return false
  return url.startsWith('file://') || url.startsWith('data:image/')
}

const formatJson = (jsonStr) => {
  try {
    const obj = typeof jsonStr === 'string' ? JSON.parse(jsonStr) : jsonStr
    return JSON.stringify(obj, null, 2).substring(0, 500)
  } catch {
    return String(jsonStr).substring(0, 500)
  }
}

onMounted(() => {
  loadSessions()
  loadTasks()
})
</script>

<style scoped>
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.page-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.filter-card {
  margin-bottom: 16px;
}

.session-summary {
  margin-bottom: 16px;
}

.step-item {
  padding-bottom: 4px;
}

.step-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.step-index {
  font-weight: 600;
  color: #409eff;
  font-size: 13px;
}

.step-time {
  font-size: 12px;
  color: #909399;
  margin-left: auto;
}

.step-screenshot {
  margin: 8px 0;
}

.step-image {
  max-height: 200px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  background: #f5f7fa;
}

.step-detail {
  margin-top: 6px;
}

.step-detail-label {
  font-size: 12px;
  color: #606266;
  margin-bottom: 4px;
}

.step-json {
  background: #f5f7fa;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  padding: 8px;
  font-size: 11px;
  font-family: 'Consolas', monospace;
  color: #606266;
  max-height: 150px;
  overflow-y: auto;
  white-space: pre-wrap;
  word-break: break-all;
  margin: 0;
}
</style>
