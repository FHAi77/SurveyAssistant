<template>
  <div class="tasks-page">

    <el-card class="provider-banner" shadow="never">
      <div class="provider-banner__content">
        <div>
          <div class="provider-banner__label">当前指纹浏览器</div>
          <div class="provider-banner__value">{{ activeBrowserLabel }}</div>
          <div class="provider-banner__hint">任务页不再区分浏览器品牌，所有新任务默认继承这里的全局设置。</div>
        </div>
        <el-button link type="primary" @click="goSettings">前往设置</el-button>
      </div>
    </el-card>

    <!-- ========== 任务列表页 ========== -->
    <div v-if="!isDetailPage">
      <div class="page-header">
        <h2 class="page-title">任务管理</h2>
        <el-button type="primary" @click="openCreateDialog">
          <el-icon><Plus /></el-icon>新建任务
        </el-button>
      </div>

      <el-card>
        <el-table :data="tasks" v-loading="loading" stripe>
          <el-table-column prop="name" label="任务名称" min-width="150" show-overflow-tooltip />
          <el-table-column prop="status" label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="getStatusType(row.status)">{{ getStatusText(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="proxy_name" label="代理" min-width="150">
            <template #default="{ row }">{{ row.proxy_name || '-' }}</template>
          </el-table-column>
          <el-table-column prop="running_windows" label="运行中" width="80">
            <template #default="{ row }">{{ row.running_windows || 0 }}</template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="180">
            <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="280" fixed="right">
            <template #default="{ row }">
              <el-button size="small" @click="goDetail(row)">详情</el-button>
              <el-button size="small" type="primary" @click="handleStart(row)" :disabled="!licenseInfo.is_activated">启动</el-button>
              <el-button v-if="row.running_windows > 0" size="small" type="danger" @click="handleStop(row)">停止</el-button>
              <el-button size="small" @click="handleEdit(row)">修改</el-button>
              <el-button size="small" type="danger" @click="handleDelete(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-empty v-if="!loading && tasks.length === 0" description="暂无任务" />
      </el-card>
    </div>

    <!-- ========== 任务详情页 ========== -->
    <div v-else class="detail-page">

      <!-- 顶部导航栏 -->
      <div class="detail-nav">
        <el-button @click="goBack">
          <el-icon><ArrowLeft /></el-icon>返回列表
        </el-button>
        <span class="detail-title">{{ currentTask.name }}</span>
        <div class="detail-actions">
          <el-button type="primary" @click="handleStart(currentTask)" :disabled="!licenseInfo.is_activated">启动</el-button>
          <el-button
            v-if="currentTask.running_windows > 0"
            type="warning"
            :loading="closingAll"
            @click="handleCloseAll"
          >
            关闭所有窗口
          </el-button>
          <el-button
            v-if="currentTask.status === 'running'"
            type="warning"
            :loading="stopping"
            @click="handleStopTask"
          >
            停止任务
          </el-button>
          <el-button @click="handleEdit(currentTask)">修改</el-button>
          <el-button type="danger" @click="handleDelete(currentTask)">删除</el-button>
        </div>
      </div>

      <!-- 基本信息 -->
      <el-card class="info-card">
        <el-descriptions :column="3" border>
          <el-descriptions-item label="任务名称">{{ currentTask.name }}</el-descriptions-item>
          <el-descriptions-item label="状态">
            <el-tag :type="getStatusType(currentTask.status)">{{ getStatusText(currentTask.status) }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="运行中窗口">{{ currentTask.running_windows || 0 }} / {{ currentTask.total_windows || 0 }}</el-descriptions-item>
          <el-descriptions-item label="问卷链接" :span="3">
            <el-link :href="currentTask.url" target="_blank" type="primary">{{ currentTask.url }}</el-link>
          </el-descriptions-item>
          <el-descriptions-item label="代理配置" :span="2">{{ currentTask.proxy_name || '不使用代理' }}</el-descriptions-item>
          <el-descriptions-item label="OS 类型">{{ currentTask.os_type || '默认（Windows）' }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ formatDateTime(currentTask.created_at) }}</el-descriptions-item>
          <el-descriptions-item label="任务 Prompt" :span="3">
            <span class="task-prompt-text">{{ currentTask.task_prompt || '（未设置）' }}</span>
          </el-descriptions-item>
          <el-descriptions-item label="自停关键词">{{ currentTask.auto_stop_keywords || '（未设置）' }}</el-descriptions-item>
          <el-descriptions-item label="启用自动化">
            <el-tag :type="currentTask.enable_automation !== 0 ? 'success' : 'info'" size="small">
              {{ currentTask.enable_automation !== 0 ? '是' : '否' }}
            </el-tag>
          </el-descriptions-item>
        </el-descriptions>
      </el-card>

      <!-- 浏览器列表 -->
      <el-card class="browser-list-card">
        <template #header>
          <div class="card-header">
            <span>浏览器窗口</span>
            <div>
              <el-button size="small" @click="refreshBrowsers" :loading="loadingBrowsers">
                <el-icon><Refresh /></el-icon>刷新
              </el-button>
              <el-button size="small" type="danger" plain :loading="deletingAll" @click="handleDeleteAllBrowsers">
                删除所有记录
              </el-button>
            </div>
          </div>
        </template>

        <el-table :data="currentTask.browsers || []" v-loading="loadingBrowsers" stripe row-key="id">
          <el-table-column prop="id" label="ID" width="80" />
          <el-table-column prop="adspower_profile_id" :label="profileIdColumnLabel" min-width="140" show-overflow-tooltip>
            <template #default="{ row }">
              <span v-if="activeBrowser.provider === 'octo_one_time'">一次性会话</span>
              <span v-else>{{ row.adspower_profile_id }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="status" label="窗口状态" width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'running' ? 'success' : 'info'" size="small">
                {{ row.status }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="automation_status" label="自动化" width="110">
            <template #default="{ row }">
              <el-tag :type="getAutomationStatusType(row.automation_status)" size="small">
                {{ getAutomationStatusText(row.automation_status || 'idle') }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="current_state" label="当前状态" width="120">
            <template #default="{ row }">
              <span class="state-text">{{ row.current_state || '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="human_intervention_count" label="人工介入" width="90">
            <template #default="{ row }">
              <span>{{ row.human_intervention_count || 0 }}次</span>
            </template>
          </el-table-column>
          <el-table-column prop="started_at" label="启动时间" width="180">
            <template #default="{ row }">{{ formatDateTime(row.started_at) }}</template>
          </el-table-column>
          <el-table-column prop="closed_at" label="关闭时间" width="180">
            <template #default="{ row }">{{ row.closed_at ? formatDateTime(row.closed_at) : '-' }}</template>
          </el-table-column>
          <el-table-column label="操作" width="280" fixed="right">
            <template #default="{ row }">
              <template v-if="row.status === 'running'">
                <el-button size="small" @click="handleVisionAnalyze(row)">分析</el-button>
                <el-button
                  v-if="row.automation_status === 'idle' || !row.automation_status"
                  size="small"
                  type="primary"
                  @click="handleStartAutomation(row)"
                >
                  启动自动化
                </el-button>
                <el-button
                  v-else
                  size="small"
                  type="warning"
                  @click="handlePauseAutomation(row)"
                >
                  {{ row.automation_status === 'paused' ? '恢复' : '暂停' }}
                </el-button>
                <el-button
                  v-if="row.automation_status === 'running' || row.automation_status === 'paused'"
                  size="small"
                  type="danger"
                  @click="handleStopAutomation(row)"
                >
                  停止自动化
                </el-button>
                <el-button size="small" type="danger" @click="handleCloseBrowser(row.id)">关闭</el-button>
              </template>
              <el-button v-else size="small" type="danger" plain @click="handleDeleteBrowser(row.id)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>

        <el-empty v-if="!loadingBrowsers && (!currentTask.browsers || currentTask.browsers.length === 0)"
          description="暂无浏览器记录" style="margin-top: 24px;" />
      </el-card>
    </div>

    <!-- ========== 新建任务对话框 ========== -->
    <el-dialog v-model="showCreateDialog" title="新建任务" width="500px">
      <el-form :model="createForm" :rules="formRules" ref="createFormRef" label-width="100px">
        <el-form-item label="任务名称" prop="name">
          <el-input v-model="createForm.name" placeholder="给任务起个名字" />
        </el-form-item>
        <el-form-item label="问卷链接" prop="url">
          <el-input v-model="createForm.url" placeholder="https://survey.example.com" />
        </el-form-item>
        <el-form-item label="代理配置" prop="proxy_id">
          <el-select v-model="createForm.proxy_id" placeholder="请选择代理（可选）" clearable style="width: 100%">
            <el-option
              v-for="proxy in proxies"
              :key="proxy.id"
              :label="proxy.name || proxy.host"
              :value="proxy.id"
            >
              <span>{{ proxy.name || proxy.host }}</span>
              <span style="float:right; color:#8492a6; font-size:12px;">{{ proxy.host }}:{{ proxy.port }}</span>
            </el-option>
          </el-select>
          <div class="form-hint">在「代理管理」中添加代理后可在此选择</div>
        </el-form-item>
        <el-form-item label="OS 类型">
          <el-select v-model="createForm.os_type" placeholder="默认桌面系统（Windows）" clearable style="width: 100%">
            <el-option label="Windows" value="Windows" />
            <el-option label="Mac OS X" value="Mac OS X" />
            <el-option label="Android" value="Android" />
            <el-option label="iOS" value="iOS" />
            <el-option label="Linux" value="Linux" />
          </el-select>
          <div class="form-hint">设置新窗口的模拟操作系统，影响 User-Agent</div>
        </el-form-item>
        <el-form-item label="任务 Prompt">
          <el-input
            v-model="createForm.task_prompt"
            type="textarea"
            :rows="3"
            placeholder="画像要求/答题策略，例如：30岁左右，中等收入群体，不要选择其他选项"
          />
          <div class="form-hint">描述被访用户画像和答题约束，作为 LLM 生成答案的上下文</div>
        </el-form-item>
        <el-form-item label="自停关键词">
          <el-input
            v-model="createForm.auto_stop_keywords"
            placeholder="感谢|完成|已提交（用|分隔）"
          />
          <div class="form-hint">检测到这些关键词时自动停止自动化答题</div>
        </el-form-item>
        <el-form-item label="启用自动化">
          <el-switch v-model="createForm.enable_automation" />
          <span class="form-hint-inline">关闭后仅保留浏览器管理，不执行自动答题</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="submitCreate" :loading="submitting">创建</el-button>
      </template>
    </el-dialog>

    <!-- ========== 启动任务对话框 ========== -->
    <el-dialog v-model="showStartDialog" title="启动任务" width="500px">
      <el-form :model="startForm" label-width="100px">
        <el-form-item label="任务名称">
          <el-input :model-value="currentTask?.name" disabled />
        </el-form-item>
        <el-form-item label="窗口数量">
          <el-input-number v-model="startForm.count" :min="1" :max="20" />
          <div class="form-hint">本次启动的独立窗口数量（1-20）</div>
        </el-form-item>
        <el-form-item label="问卷链接">
          <el-input :model-value="currentTask?.url" disabled />
        </el-form-item>
        <el-form-item label="代理配置">
          <el-input :model-value="currentTask?.proxy_name || '不使用代理'" disabled />
        </el-form-item>
        <el-form-item label="OS 类型">
          <el-select v-model="startForm.os_type" placeholder="默认桌面系统（Windows）" clearable style="width: 100%">
            <el-option label="Windows" value="Windows" />
            <el-option label="Mac OS X" value="Mac OS X" />
            <el-option label="Android" value="Android" />
            <el-option label="iOS" value="iOS" />
            <el-option label="Linux" value="Linux" />
          </el-select>
          <div class="form-hint">设置新窗口的模拟操作系统，影响 User-Agent</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showStartDialog = false">取消</el-button>
        <el-button type="primary" @click="submitStart" :loading="submitting">确认启动</el-button>
      </template>
    </el-dialog>

    <!-- ========== 编辑任务对话框 ========== -->
    <el-dialog v-model="showEditDialog" title="编辑任务" width="500px">
      <el-form :model="editForm" :rules="formRules" ref="editFormRef" label-width="100px">
        <el-form-item label="任务名称" prop="name">
          <el-input v-model="editForm.name" placeholder="给任务起个名字" />
        </el-form-item>
        <el-form-item label="问卷链接" prop="url">
          <el-input v-model="editForm.url" placeholder="https://survey.example.com" />
        </el-form-item>
        <el-form-item label="代理配置" prop="proxy_id">
          <el-select v-model="editForm.proxy_id" placeholder="请选择代理（可选）" clearable style="width: 100%">
            <el-option
              v-for="proxy in proxies"
              :key="proxy.id"
              :label="proxy.name || proxy.host"
              :value="proxy.id"
            >
              <span>{{ proxy.name || proxy.host }}</span>
              <span style="float:right; color:#8492a6; font-size:12px;">{{ proxy.host }}:{{ proxy.port }}</span>
            </el-option>
          </el-select>
          <div class="form-hint">留空则不使用代理</div>
        </el-form-item>
        <el-form-item label="OS 类型">
          <el-select v-model="editForm.os_type" placeholder="默认桌面系统（Windows）" clearable style="width: 100%">
            <el-option label="Windows" value="Windows" />
            <el-option label="Mac OS X" value="Mac OS X" />
            <el-option label="Android" value="Android" />
            <el-option label="iOS" value="iOS" />
            <el-option label="Linux" value="Linux" />
          </el-select>
          <div class="form-hint">设置新窗口的模拟操作系统，影响 User-Agent</div>
        </el-form-item>
        <el-form-item label="任务 Prompt">
          <el-input
            v-model="editForm.task_prompt"
            type="textarea"
            :rows="3"
            placeholder="画像要求/答题策略"
          />
        </el-form-item>
        <el-form-item label="自停关键词">
          <el-input v-model="editForm.auto_stop_keywords" placeholder="感谢|完成|已提交" />
        </el-form-item>
        <el-form-item label="启用自动化">
          <el-switch v-model="editForm.enable_automation" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showEditDialog = false">取消</el-button>
        <el-button type="primary" @click="submitEdit" :loading="submitting">保存</el-button>
      </template>
    </el-dialog>

    <!-- ========== 人工介入弹窗 ========== -->
    <HumanIntervention
      v-model="showHumanIntervention"
      :intervention="currentIntervention"
      @resume="onHumanResume"
      @skip="onHumanSkip"
      @abort="onHumanAbort"
    />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, ArrowLeft, Refresh } from '@element-plus/icons-vue'
import {
  api,
  getStatusText,
  getStatusType,
  formatDateTime,
  getAutomationStatusText,
  getAutomationStatusType,
  startAutomation,
  pauseAutomation,
  resumeAutomation,
  stopAutomation,
  getAutomationStatus,
  analyzeVision,
  humanCallback,
} from '../utils/api.js'
import HumanIntervention from './HumanIntervention.vue'

const tasks = ref([])
const proxies = ref([])
const loading = ref(false)
const submitting = ref(false)
const closingAll = ref(false)

const currentTask = ref(null)
const isDetailPage = ref(false)
const activeBrowser = ref({ provider: 'adspower' })
const activeBrowserLabel = computed(() => {
  const provider = activeBrowser.value?.provider
  if (provider === 'octo_one_time') return 'Octo（一次性）'
  return 'AdsPower'
})
const isOctoMode = computed(() => activeBrowser.value?.provider === 'octo_one_time')
const profileIdColumnLabel = computed(() => isOctoMode.value ? '会话类型' : 'Profile ID')

const licenseInfo = ref({ is_activated: false, is_trial: false, days_remaining: 0 })

const showCreateDialog = ref(false)
const showStartDialog = ref(false)
const showEditDialog = ref(false)

const createFormRef = ref(null)
const editFormRef = ref(null)

const createForm = ref({ name: '', url: '', proxy_id: null, os_type: '', task_prompt: '', auto_stop_keywords: '', enable_automation: true })
const startForm = ref({ count: 1, os_type: '' })
const editForm = ref({ id: null, name: '', url: '', proxy_id: null, os_type: '', task_prompt: '', auto_stop_keywords: '', enable_automation: true })

const formRules = {
  name: [{ required: true, message: '请输入任务名称', trigger: 'blur' }],
  url: [{ required: true, message: '请输入问卷链接', trigger: 'blur' }]
}

const loadLicenseInfo = async () => {
  try {
    const res = await api('/license/info')
    // /license/info 返回 LicenseInfoResponse 直接序列化，无 data 包装
    licenseInfo.value = res || { is_activated: false, is_trial: false, days_remaining: 0, license_type: null }
  } catch {
    licenseInfo.value = { is_activated: false, is_trial: false, days_remaining: 0, license_type: null }
  }
}

const loadActiveBrowser = async () => {
  try {
    const response = await api('/settings/active-browser')
    activeBrowser.value = response.data || { provider: 'adspower' }
  } catch {
    activeBrowser.value = { provider: 'adspower' }
  }
}

// ========== 列表操作 ==========

const loadTasks = async () => {
  loading.value = true
  try {
    const response = await api('/tasks')
    tasks.value = response.data?.items || []
  } catch (error) {
    ElMessage.error('加载任务失败: ' + error.message)
  } finally {
    loading.value = false
  }
}

const loadProxies = async () => {
  try {
    const response = await api('/proxies/list', { method: 'GET' })
    const list = response.data?.list ?? response.data ?? null
    proxies.value = Array.isArray(list) ? list : []
  } catch {
    proxies.value = []
  }
}

const openCreateDialog = async () => {
  if (!licenseInfo.value.is_activated) {
    ElMessage.warning('需要有效授权才能创建任务，请先购买授权')
    return
  }
  if (!activeBrowser.value?.provider) {
    await loadActiveBrowser()
  }
  await loadProxies()
  createForm.value = { name: '', url: '', proxy_id: null, os_type: '', task_prompt: '', auto_stop_keywords: '', enable_automation: true }
  showCreateDialog.value = true
}

const submitCreate = async () => {
  const valid = await createFormRef.value?.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    const data = {
      name: createForm.value.name,
      url: createForm.value.url,
      proxy_id: createForm.value.proxy_id || null,
      os_type: createForm.value.os_type || '',
      task_prompt: createForm.value.task_prompt || '',
      auto_stop_keywords: createForm.value.auto_stop_keywords || '',
      enable_automation: createForm.value.enable_automation ? 1 : 0,
    }
    await api('/tasks', { method: 'POST', _body: data })
    ElMessage.success('任务创建成功')
    showCreateDialog.value = false
    loadTasks()
  } catch (error) {
    const errType = error.data?.error || error.data?.detail?.error_type
    if (errType === 'LICENSE_REQUIRED') {
      await loadLicenseInfo()
    }
    const errMsg = errType ? `${errType}: ${error.message}` : error.message
    ElMessage.error(errMsg)
  } finally {
    submitting.value = false
  }
}

const handleStart = (task) => {
  if (!licenseInfo.value.is_activated) {
    ElMessage.warning('需要有效授权才能启动任务，请先购买授权')
    return
  }
  currentTask.value = task
  startForm.value.count = 1
  startForm.value.os_type = task.os_type || ''
  showStartDialog.value = true
}

const submitStart = async () => {
  submitting.value = true
  try {
    const res = await api(`/tasks/${currentTask.value.id}/start`, {
      method: 'POST',
      _body: { count: startForm.value.count, os_type: startForm.value.os_type }
    })
    const r = res.data

    const allFailures = [
      ...(r.failed_reuse || []),
      ...(r.failed_new || []),
      ...(r.failed_new_from_limit || []),
    ]

    if (allFailures.length > 0) {
      const lines = allFailures.map(f => {
        const id = f.browser_id || f.index || f.profile_id || '?'
        return `窗口 ${id}: ${f.reason}`
      })
      ElMessage.error({
        message: `启动失败：\n${lines.join('\n')}`,
        duration: 0,
        showClose: true,
      })
    } else {
      const parts = [
        r.reused?.length ? `复用 ${r.reused.length} 个窗口` : '',
        r.created?.length ? `新建 ${r.created.length} 个窗口` : '',
        r.reused_from_limit?.length ? `复用已有 Profile ${r.reused_from_limit.length} 个窗口` : '',
      ].filter(Boolean)
      ElMessage.success(parts.join('；') || '操作完成')
    }

    showStartDialog.value = false
    loadTasks()
    if (isDetailPage.value) {
      refreshBrowsers()
    }
  } catch (error) {
    const errDetail = error.data?.detail || error.data?.error || error.message
    const errType = error.data?.detail?.error_type || error.data?.error
    if (errType === 'LICENSE_REQUIRED') {
      await loadLicenseInfo()
    }
    const isBrowserError = String(errDetail).includes('AdsPower') ||
      String(errDetail).includes('Octo') ||
      String(errDetail).includes('指纹浏览器') ||
      String(errDetail).includes('BrowserProviderError')
    ElMessage.error({
      message: isBrowserError
        ? `${errDetail}\n请到「系统配置 → 指纹浏览器设置」检查浏览器配置。`
        : `启动失败：${errDetail}`,
      duration: 0,
      showClose: true,
    })
  } finally {
    submitting.value = false
  }
}

const handleStop = async (task) => {
  try {
    await ElMessageBox.confirm('确定要停止此任务吗？这将关闭所有运行中的窗口。', '确认停止', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    const stopRes = await api(`/tasks/${task.id}/stop`, { method: 'POST' })
    const failedStops = stopRes.data?.failed_stops
    if (failedStops?.length > 0) {
      const lines = failedStops.map(f => {
        const id = f.browser_id || f.profile_uuid || '?'
        return `窗口 ${id}: ${f.reason}`
      })
      ElMessage.warning({
        message: `已关闭 ${stopRes.data?.closed_count || 0} 个窗口，失败 ${failedStops.length} 个：\n${lines.join('\n')}`,
        duration: 0,
        showClose: true,
      })
    } else {
      ElMessage.success('任务已停止，所有窗口已关闭')
    }
    loadTasks()
    if (isDetailPage.value) {
      refreshBrowsers()
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('停止任务失败: ' + error.message)
    }
  }
}

const handleEdit = async (task) => {
  await loadProxies()
  currentTask.value = task
  editForm.value = {
    id: task.id,
    name: task.name,
    url: task.url,
    proxy_id: task.proxy_id || null,
    os_type: task.os_type || '',
    task_prompt: task.task_prompt || '',
    auto_stop_keywords: task.auto_stop_keywords || '',
    enable_automation: task.enable_automation !== 0,
  }
  showEditDialog.value = true
}

const submitEdit = async () => {
  const valid = await editFormRef.value?.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    const data = {
      name: editForm.value.name,
      url: editForm.value.url,
      proxy_id: editForm.value.proxy_id || null,
      os_type: editForm.value.os_type || '',
      task_prompt: editForm.value.task_prompt || '',
      auto_stop_keywords: editForm.value.auto_stop_keywords || '',
      enable_automation: editForm.value.enable_automation ? 1 : 0,
    }
    await api(`/tasks/${editForm.value.id}`, { method: 'PUT', _body: data })
    ElMessage.success('任务更新成功')
    showEditDialog.value = false
    loadTasks()
    if (isDetailPage.value) {
      refreshBrowsers()
    }
  } catch (error) {
    ElMessage.error('更新任务失败: ' + error.message)
  } finally {
    submitting.value = false
  }
}

const handleDelete = async (task) => {
  try {
    await ElMessageBox.confirm('确定要删除此任务吗？这将删除该任务相关的所有数据。', '确认删除', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await api(`/tasks/${task.id}`, { method: 'DELETE' })
    ElMessage.success('任务已删除')
    if (isDetailPage.value && currentTask.value?.id === task.id) {
      goBack()
    }
    loadTasks()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除任务失败: ' + error.message)
    }
  }
}

// ========== 详情页操作 ==========

const loadingBrowsers = ref(false)
const deletingAll = ref(false)
const stopping = ref(false)


const handleCloseAll = async () => {
  try {
    await ElMessageBox.confirm(
      `确定要关闭「${currentTask.value.name}」的所有运行中窗口吗？`,
      '关闭所有窗口',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    closingAll.value = true
    const stopRes = await api(`/tasks/${currentTask.value.id}/stop`, { method: 'POST' })
    const failedStops = stopRes.data?.failed_stops
    if (failedStops?.length > 0) {
      const lines = failedStops.map(f => {
        const id = f.browser_id || f.profile_uuid || '?'
        return `窗口 ${id}: ${f.reason}`
      })
      ElMessage.warning({
        message: `已关闭 ${stopRes.data?.closed_count || 0} 个窗口，失败 ${failedStops.length} 个：\n${lines.join('\n')}`,
        duration: 0,
        showClose: true,
      })
    } else {
      ElMessage.success('所有窗口已关闭')
    }
    await refreshBrowsers()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('操作失败: ' + error.message)
    }
  } finally {
    closingAll.value = false
  }
}

const handleStopTask = async () => {
  try {
    await ElMessageBox.confirm('确定要停止该任务吗？将关闭所有窗口并将任务状态改为等待。', '停止任务', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    stopping.value = true
    const stopRes = await api(`/tasks/${currentTask.value.id}/stop`, { method: 'POST' })
    const failedStops = stopRes.data?.failed_stops
    if (failedStops?.length > 0) {
      const lines = failedStops.map(f => {
        const id = f.browser_id || f.profile_uuid || '?'
        return `窗口 ${id}: ${f.reason}`
      })
      ElMessage.warning({
        message: `已关闭 ${stopRes.data?.closed_count || 0} 个窗口，失败 ${failedStops.length} 个：\n${lines.join('\n')}`,
        duration: 0,
        showClose: true,
      })
    } else {
      ElMessage.success('任务已停止')
    }
    await loadTasks()
    if (isDetailPage.value) {
      refreshBrowsers()
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('停止失败: ' + error.message)
    }
  } finally {
    stopping.value = false
  }
}

const handleCloseBrowser = async (browserId) => {
  if (!browserId) return
  try {
    await ElMessageBox.confirm('确定要关闭此浏览器吗？', '确认关闭', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await api(`/browsers/${browserId}/close`, { method: 'POST' })
    ElMessage.success('浏览器已关闭')
    await refreshBrowsers()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('关闭浏览器失败: ' + error.message)
    }
  }
}

const handleDeleteBrowser = async (browserId) => {
  try {
    await ElMessageBox.confirm('确定要删除此浏览器记录吗？', '确认删除', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await api(`/browsers/${browserId}`, { method: 'DELETE' })
    ElMessage.success('记录已删除')
    await refreshBrowsers()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败: ' + error.message)
    }
  }
}

const handleDeleteAllBrowsers = async () => {
  try {
    await ElMessageBox.confirm(
      `将关闭所有窗口并删除记录，是否确认？`,
      '删除所有记录',
      { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
    )
    deletingAll.value = true
    const res = await api(`/browsers/by-task/${currentTask.value.id}`, { method: 'DELETE' })
    ElMessage.success(`已删除 ${res.data?.deleted_count ?? 0} 条窗口记录`)
    await refreshBrowsers()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('操作失败: ' + error.message)
    }
  } finally {
    deletingAll.value = false
  }
}

const showHumanIntervention = ref(false)
const currentIntervention = ref(null)

// 人工介入处理
const handleHumanIntervention = (intervention) => {
  currentIntervention.value = intervention
  showHumanIntervention.value = true
}

const onHumanResume = async (intervention) => {
  try {
    await humanCallback(intervention.task_id, intervention.id, 'resume')
    ElMessage.success('已恢复自动化')
    await refreshBrowsers()
  } catch (error) {
    ElMessage.error('操作失败: ' + error.message)
  }
}

const onHumanSkip = async (intervention) => {
  try {
    await humanCallback(intervention.task_id, intervention.id, 'skip_page')
    ElMessage.info('已跳过当前页')
    await refreshBrowsers()
  } catch (error) {
    ElMessage.error('操作失败: ' + error.message)
  }
}

const onHumanAbort = async (intervention) => {
  try {
    await stopAutomation(intervention.task_id, intervention.browser_id)
    await humanCallback(intervention.task_id, intervention.id, 'abort')
    ElMessage.warning('任务已中止')
    await refreshBrowsers()
  } catch (error) {
    ElMessage.error('操作失败: ' + error.message)
  }
}

// ========== 自动化操作 ==========

const handleVisionAnalyze = async (browser) => {
  try {
    ElMessage.info('正在分析页面...')
    const res = await analyzeVision(currentTask.value.id, browser.id, {})
    if (res.ok) {
      const controlCount = res.vision?.controls?.length || 0
      ElMessage.success(`识别完成：${controlCount} 个控件`)
      if (res.automation_result) {
        ElMessage.info(res.automation_result.reason || '自动化执行完成')
      }
    } else {
      ElMessage.error('分析失败: ' + (res.error || '未知错误'))
    }
    await refreshBrowsers()
  } catch (error) {
    ElMessage.error('分析失败: ' + error.message)
  }
}

const handleStartAutomation = async (browser) => {
  try {
    const res = await startAutomation(currentTask.value.id, [browser.id])
    if (res.success) {
      ElMessage.success('自动化已启动')
    } else {
      ElMessage.error(res.message || '启动失败')
    }
    await refreshBrowsers()
  } catch (error) {
    ElMessage.error('启动失败: ' + error.message)
  }
}

const handlePauseAutomation = async (browser) => {
  try {
    let res
    if (browser.automation_status === 'paused') {
      res = await resumeAutomation(null, browser.id)
      if (res.success) ElMessage.success('自动化已恢复')
    } else {
      res = await pauseAutomation(null, browser.id)
      if (res.success) ElMessage.success('自动化已暂停')
    }
    await refreshBrowsers()
  } catch (error) {
    ElMessage.error('操作失败: ' + error.message)
  }
}

const handleResumeAutomation = async (browser) => {
  try {
    const res = await resumeAutomation(null, browser.id)
    if (res.success) {
      ElMessage.success('自动化已恢复')
    }
    await refreshBrowsers()
  } catch (error) {
    ElMessage.error('恢复失败: ' + error.message)
  }
}

const handleStopAutomation = async (browser) => {
  try {
    const res = await stopAutomation(null, browser.id)
    if (res.success) {
      ElMessage.success('自动化已停止')
    }
    await refreshBrowsers()
  } catch (error) {
    ElMessage.error('停止失败: ' + error.message)
  }
}

// ========== 自动刷新 ==========

let statusPollTimer = null

const startStatusPoll = () => {
  stopStatusPoll()
  statusPollTimer = setInterval(async () => {
    if (!isDetailPage.value || !currentTask.value) return
    // 复用 refreshBrowsers 的原地替换逻辑，保证 Vue 响应式正确更新
    await refreshBrowsers()
    // 检查是否有等待人工介入的
    for (const b of (currentTask.value?.browsers || [])) {
      if (b.automation_status === 'waiting_human') {
        ElMessage.warning({
          message: `窗口 ${b.id} 需要人工介入`,
          duration: 0,
          showClose: true,
        })
      }
    }
  }, 5000)
}

const stopStatusPoll = () => {
  if (statusPollTimer) {
    clearInterval(statusPollTimer)
    statusPollTimer = null
  }
}

const goSettings = () => {
  window.location.hash = '#/settings'
}

onMounted(() => {
  loadTasks()
  loadLicenseInfo()
  loadActiveBrowser()
})

onUnmounted(() => {
  stopStatusPoll()
})

// 详情页进入时开始轮询
const goDetail = async (task) => {
  loading.value = true
  try {
    const response = await api(`/tasks/${task.id}`)
    currentTask.value = response.data
    isDetailPage.value = true
    startStatusPoll()
  } catch (error) {
    ElMessage.error('加载任务详情失败: ' + error.message)
  } finally {
    loading.value = false
  }
}

const goBack = () => {
  isDetailPage.value = false
  currentTask.value = null
  stopStatusPoll()
  loadTasks()
}

const refreshBrowsers = async () => {
  if (!currentTask.value) return
  loadingBrowsers.value = true
  try {
    const response = await api(`/tasks/${currentTask.value.id}`)
    const data = response.data
    // 原地替换 browsers 数组，保证 Vue 响应式正确更新表格行
    if (currentTask.value.browsers) {
      currentTask.value.browsers.splice(0, currentTask.value.browsers.length,
        ...(data.browsers || []))
    } else {
      currentTask.value.browsers = data.browsers || []
    }
  } catch (error) {
    ElMessage.error('刷新失败: ' + error.message)
  } finally {
    loadingBrowsers.value = false
  }
}
</script>

<style scoped>
.tasks-page {
  padding: 16px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.page-title {
  font-size: 20px;
  font-weight: 500;
  margin: 0;
}

.provider-banner {
  margin-bottom: 16px;
  border: 1px solid var(--el-border-color-light);
}

.provider-banner__content {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.provider-banner__label {
  font-size: 12px;
  color: #909399;
  margin-bottom: 4px;
}

.provider-banner__value {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.provider-banner__hint {
  margin-top: 6px;
  font-size: 12px;
  color: #606266;
}

/* ---- 详情页 ---- */
.detail-page {
  max-width: 1100px;
}

.detail-nav {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 16px;
}

.detail-title {
  font-size: 18px;
  font-weight: 600;
  flex: 1;
}

.detail-actions {
  display: flex;
  gap: 8px;
}

.info-card {
  margin-bottom: 16px;
}

.browser-list-card {
  margin-bottom: 16px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

/* ---- 通用 ---- */
.form-hint {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.form-hint-inline {
  font-size: 12px;
  color: #909399;
  margin-left: 8px;
}

.state-text {
  font-size: 12px;
  color: #606266;
}

.task-prompt-text {
  font-size: 13px;
  color: #606266;
  white-space: pre-wrap;
  word-break: break-all;
}
</style>
