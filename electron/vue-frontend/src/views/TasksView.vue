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
          <el-table-column prop="proxy_name" label="代理" min-width="100">
            <template #default="{ row }">{{ row.proxy_name || '-' }}</template>
          </el-table-column>
          <el-table-column prop="running_windows" label="运行中" width="80">
            <template #default="{ row }">{{ row.running_windows || 0 }}</template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="180">
            <template #default="{ row }">{{ formatDateTime(row.created_at) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="260" fixed="right">
            <template #default="{ row }">
              <el-button size="small" @click="goDetail(row)">任务控制台</el-button>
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
          <el-button @click="openAutomationConfig(currentTask)">自动化配置</el-button>
          <el-button @click="handleEdit(currentTask)">修改</el-button>
          <el-button type="danger" @click="handleDelete(currentTask)">删除</el-button>
        </div>
      </div>

      <!-- 基本信息 -->
      <el-card class="info-card">
        <el-descriptions :column="3" border>
          <el-descriptions-item label="任务名称">{{ currentTask.name }}</el-descriptions-item>
          <el-descriptions-item label="运行中窗口">{{ currentTask.running_windows || 0 }} / {{ currentTask.total_windows || 0 }}</el-descriptions-item>
          <el-descriptions-item label="代理配置">{{ currentTask.proxy_name || '不使用代理' }}</el-descriptions-item>
          <el-descriptions-item label="问卷链接" :span="3">
            <div class="url-link-wrapper">
              <el-link :href="currentTask.url" target="_blank" type="primary">{{ currentTask.url }}</el-link>
            </div>
          </el-descriptions-item>
          <el-descriptions-item label="OS 类型">{{ currentTask.os_type || '默认（Windows）' }}</el-descriptions-item>
          <el-descriptions-item label="保持窗口数量">{{ currentTask.maintain_count || 1 }}</el-descriptions-item>
          <el-descriptions-item label="创建时间">{{ formatDateTime(currentTask.created_at) }}</el-descriptions-item>
          <el-descriptions-item v-if="currentTask.error_message" label="维持提示" :span="3">
            <span style="color:#e6a23c">{{ currentTask.error_message }}</span>
          </el-descriptions-item>
        </el-descriptions>
      </el-card>

      <!-- 浏览器列表 -->
      <el-card class="browser-list-card">
        <template #header>
          <div class="card-header">
            <span>浏览器窗口</span>
            <div>
              <el-button v-if="!currentTask.keep_running" size="small" type="primary" :loading="startingKeep" @click="handleStart(currentTask)" :disabled="!licenseInfo.is_activated || licenseInfo.is_expired">
                启动
              </el-button>
              <el-button v-else size="small" type="danger" plain :loading="stoppingKeep" @click="handleStopKeep">
                停止
              </el-button>
              <el-tag v-if="currentTask.keep_running" type="success" size="small" style="margin: 0 8px">
                自动维持中（保持 {{ currentTask.maintain_count || 1 }} 个）
              </el-tag>
              <span v-if="currentTask.keep_running" style="display:inline-block;width:12px"></span>
              <el-button
                size="small"
                type="warning"
                :loading="closingAll"
                :disabled="(currentTask.running_windows || 0) === 0"
                @click="handleCloseAll"
              >
                关闭所有窗口
              </el-button>
              <el-tooltip :disabled="!currentTask.keep_running" content="自动维持中，请先点击停止" placement="top">
                <span>
                  <el-button size="small" type="danger" plain :loading="deletingAll" :disabled="!!currentTask.keep_running" style="margin-left:8px" @click="handleDeleteAllBrowsers">
                    删除所有记录
                  </el-button>
                </span>
              </el-tooltip>
            </div>
          </div>
        </template>

        <el-table :data="currentTask.browsers || []" v-loading="loadingBrowsers" stripe row-key="id" style="width: 100%">
          <el-table-column prop="id" label="ID" min-width="80" />
          <el-table-column prop="status" label="窗口状态" min-width="100">
            <template #default="{ row }">
              <el-tag :type="row.status === 'running' ? 'success' : 'info'" size="small">
                {{ row.status }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="automation_status" label="自动化" min-width="110">
            <template #default="{ row }">
              <el-tag :type="getAutomationStatusType(row.automation_status)" size="small">
                {{ getAutomationStatusText(row.automation_status || 'idle') }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="current_state" label="当前状态" min-width="120">
            <template #default="{ row }">
              <span class="state-text">{{ row.current_state || '-' }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="human_intervention_count" label="人工介入" min-width="90">
            <template #default="{ row }">
              <span>{{ row.human_intervention_count || 0 }}次</span>
            </template>
          </el-table-column>
          <el-table-column prop="started_at" label="启动时间" min-width="180">
            <template #default="{ row }">{{ formatDateTime(row.started_at) }}</template>
          </el-table-column>
          <el-table-column prop="closed_at" label="关闭时间" min-width="180">
            <template #default="{ row }">{{ row.closed_at ? formatDateTime(row.closed_at) : '-' }}</template>
          </el-table-column>
          <el-table-column label="操作" width="360" fixed="right">
            <template #default="{ row }">
              <template v-if="row.status === 'running'">
                <el-button size="small" @click="handleHistoryAnswers(row)">历史答案</el-button>
                <el-button size="small" @click="openPersonaDialog(row)">画像</el-button>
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
              <template v-else>
                <el-button size="small" @click="handleHistoryAnswers(row)">历史答案</el-button>
                <el-button size="small" @click="openPersonaDialog(row)">画像</el-button>
                <el-button size="small" type="danger" plain @click="handleDeleteBrowser(row.id)">删除</el-button>
              </template>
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
            <el-option v-for="opt in osOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
          <div class="form-hint">设置新窗口的模拟操作系统，影响 User-Agent</div>
        </el-form-item>
        <el-form-item label="保持窗口数量">
          <el-input-number v-model="createForm.maintain_count" :min="1" :max="20" />
          <div class="form-hint">点击「启动」后自动维持该数量的运行窗口，窗口被关闭会自动补充</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="submitCreate" :loading="submitting">创建</el-button>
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
            <el-option v-for="opt in osOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
          <div class="form-hint">设置新窗口的模拟操作系统，影响 User-Agent</div>
        </el-form-item>
        <el-form-item label="保持窗口数量">
          <el-input-number v-model="editForm.maintain_count" :min="1" :max="20" />
          <div class="form-hint">自动维持的运行窗口数量，修改后下一轮维持检查生效</div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showEditDialog = false">取消</el-button>
        <el-button type="primary" @click="submitEdit" :loading="submitting">保存</el-button>
      </template>
    </el-dialog>

    <!-- ========== 自动化配置弹窗 ========== -->
    <AutomationConfigDialog
      v-model="showAutomationConfig"
      :task-id="automationConfigTaskId"
      :task-name="automationConfigTaskName"
      @saved="onAutomationConfigSaved"
    />

    <!-- ========== 人工介入弹窗 ========== -->
    <HumanIntervention
      v-model="showHumanIntervention"
      :intervention="currentIntervention"
      @resume="onHumanResume"
      @skip="onHumanSkip"
      @abort="onHumanAbort"
    />

    <!-- ========== 历史答案抽屉 ========== -->
    <el-drawer v-model="showHistoryDrawer" title="窗口历史答案" size="50%" direction="rtl">
      <div v-if="currentHistoryBrowser" class="history-summary">
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="窗口 ID">{{ currentHistoryBrowser.id }}</el-descriptions-item>
          <el-descriptions-item label="Profile ID">{{ currentHistoryBrowser.adspower_profile_id || '-' }}</el-descriptions-item>
        </el-descriptions>
      </div>

      <el-table v-if="historyAnswers.length > 0" :data="historyAnswers" stripe style="margin-top: 16px">
        <el-table-column prop="question_text" label="题目" min-width="180" show-overflow-tooltip />
        <el-table-column prop="answer_text" label="填写答案" min-width="180" show-overflow-tooltip />
        <el-table-column prop="question_key" label="题目标识" width="120" show-overflow-tooltip />
      </el-table>
      <el-empty v-else description="暂无历史答案记录" style="margin-top: 24px;" />
    </el-drawer>

    <!-- ========== 窗口样本画像对话框 ========== -->
    <el-dialog v-model="showPersonaDialog" title="窗口样本画像" width="560px">
      <el-input
        v-model="personaRequirements"
        type="textarea"
        :rows="4"
        placeholder="输入画像要求，留空则使用任务级画像要求（窗口要求权重大于任务要求）"
      />
      <div v-if="personaResult" class="persona-result">
        <div class="persona-result-title">当前画像</div>
        <el-table :data="personaTableData" stripe style="width: 100%" size="small">
          <el-table-column prop="field" label="字段" min-width="120" show-overflow-tooltip />
          <el-table-column prop="value" label="内容" min-width="200" show-overflow-tooltip />
        </el-table>
      </div>
      <template #footer>
        <el-button @click="showPersonaDialog = false">关闭</el-button>
        <el-button type="primary" @click="submitGeneratePersona" :loading="personaGenerating">生成</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, ArrowLeft } from '@element-plus/icons-vue'
import {
  api,
  formatDateTime,
  getAutomationStatusText,
  getAutomationStatusType,
  startAutomation,
  pauseAutomation,
  resumeAutomation,
  stopAutomation,
  humanCallback,
  getPendingInterventions,
  generateWindowPersona,
  getBrowserHistoryAnswers,
  getPersona,
} from '../utils/api.js'
import HumanIntervention from './HumanIntervention.vue'
import AutomationConfigDialog from '../components/AutomationConfigDialog.vue'

const emit = defineEmits(['navigate', 'automation-change'])

const tasks = ref([])
const proxies = ref([])
const loading = ref(false)
const submitting = ref(false)
const closingAll = ref(false)

// 历史答案/画像相关变量
const showHistoryDrawer = ref(false)
const currentHistoryBrowser = ref(null)
const historyAnswers = ref([])

const showPersonaDialog = ref(false)
const currentPersonaBrowser = ref(null)
const personaRequirements = ref('')
const personaResult = ref(null)
const personaGenerating = ref(false)

const currentTask = ref(null)
const isDetailPage = ref(false)
const activeBrowser = ref({ provider: 'adspower' })
const activeBrowserLabel = computed(() => {
  const provider = activeBrowser.value?.provider
  if (provider === 'octo_one_time') return 'Octo Browser'
  return 'AdsPower'
})
const isOctoMode = computed(() => activeBrowser.value?.provider === 'octo_one_time')

const personaTableData = computed(() => {
  if (!personaResult.value || typeof personaResult.value !== 'object') return []
  return Object.entries(personaResult.value)
    .filter(([key]) => key !== 'raw_text')
    .map(([key, value]) => ({
      field: key,
      value: typeof value === 'object' ? JSON.stringify(value) : String(value),
    }))
})

const octoSupportedOs = [
  { label: 'Windows', value: 'Windows' },
  { label: 'Mac OS X', value: 'Mac OS X' },
  { label: 'Android', value: 'Android' },
  { label: 'iOS（映射为 mac）', value: 'iOS' },
]
const allOsOptions = [
  { label: 'Windows', value: 'Windows' },
  { label: 'Mac OS X', value: 'Mac OS X' },
  { label: 'Android', value: 'Android' },
  { label: 'iOS', value: 'iOS' },
  { label: 'Linux', value: 'Linux' },
]
const osOptions = computed(() => isOctoMode.value ? octoSupportedOs : allOsOptions)

const licenseInfo = ref({ is_activated: false, is_trial: false, days_remaining: 0, is_expired: true })

const showCreateDialog = ref(false)
const showEditDialog = ref(false)
const showAutomationConfig = ref(false)
const automationConfigTaskId = ref(null)
const automationConfigTaskName = ref('')
const startingKeep = ref(false)
const stoppingKeep = ref(false)

const createFormRef = ref(null)
const editFormRef = ref(null)

const createForm = ref({ name: '', url: '', proxy_id: null, os_type: '', maintain_count: 1 })
const editForm = ref({ id: null, name: '', url: '', proxy_id: null, os_type: '', maintain_count: 1 })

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
  if (!licenseInfo.value.is_activated || licenseInfo.value.is_expired) {
    ElMessage.warning('需要有效授权才能创建任务，请先购买授权')
    return
  }
  if (!activeBrowser.value?.provider) {
    await loadActiveBrowser()
  }
  await loadProxies()
  createForm.value = { name: '', url: '', proxy_id: null, os_type: '', maintain_count: 1 }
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
      maintain_count: createForm.value.maintain_count || 1,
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

const handleStart = async (task) => {
  if (!licenseInfo.value.is_activated || licenseInfo.value.is_expired) {
    ElMessage.warning('需要有效授权才能启动任务，请先购买授权')
    return
  }
  currentTask.value = task
  startingKeep.value = true
  try {
    const res = await api(`/tasks/${task.id}/keep/start`, { method: 'POST' })
    const d = res.data || {}
    currentTask.value.keep_running = 1
    currentTask.value.maintain_count = d.maintain_count || currentTask.value.maintain_count || 1
    ElMessage.success(`已启动，自动维持 ${d.maintain_count || 1} 个窗口，正在补齐…`)
    if (isDetailPage.value) {
      await refreshBrowsers()
      startStatusPoll()
      emit('automation-change', true) // 通知 App 开始全局轮询
    }
  } catch (error) {
    const errDetail = error.data?.detail || error.data?.error || error.message
    const errType = error.data?.detail?.error_type || error.data?.error
    if (errType === 'LICENSE_REQUIRED') {
      await loadLicenseInfo()
    }
    ElMessage.error({
      message: `启动失败：${typeof errDetail === 'string' ? errDetail : (errDetail?.message || '未知错误')}`,
      duration: 0,
      showClose: true,
    })
  } finally {
    startingKeep.value = false
  }
}

const handleStopKeep = async () => {
  if (!currentTask.value) return
  stoppingKeep.value = true
  try {
    await api(`/tasks/${currentTask.value.id}/keep/stop`, { method: 'POST' })
    currentTask.value.keep_running = 0
    ElMessage.success('已停止自动维持（已开启的窗口不受影响）')
    await refreshBrowsers()
  } catch (error) {
    ElMessage.error('停止失败: ' + error.message)
  } finally {
    stoppingKeep.value = false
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
    maintain_count: task.maintain_count || 1,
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
      maintain_count: editForm.value.maintain_count || 1,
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
    // 检查是否还有运行中的窗口
    const hasRunning = (currentTask.value?.browsers || []).some(b => b.status === 'running')
    emit('automation-change', hasRunning)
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
const notifiedInterventionIds = ref(new Set())

// 人工介入处理
const handleHumanIntervention = (intervention) => {
  currentIntervention.value = intervention
  showHumanIntervention.value = true
  notifiedInterventionIds.value.add(intervention.id)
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

const handleStartAutomation = async (browser) => {
  try {
    // 不再自动进行窗口画像；若窗口没有画像，提示用户先生成画像
    const personaRes = await getPersona(currentTask.value.id, String(browser.id))
    if (!personaRes.success || !personaRes.data?.persona) {
      ElMessage.warning('请先为该窗口生成画像，再启动自动化')
      openPersonaDialog(browser)
      return
    }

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
      ElMessage.success(res.message || '自动化已停止')
    } else {
      ElMessage.warning(res.message || '停止失败')
    }
    await refreshBrowsers()
  } catch (error) {
    ElMessage.error('停止失败: ' + error.message)
  }
}

// ========== 历史答案/画像 ==========

const handleHistoryAnswers = async (browser) => {
  currentHistoryBrowser.value = browser
  historyAnswers.value = []
  showHistoryDrawer.value = true
  try {
    const response = await getBrowserHistoryAnswers(browser.id)
    historyAnswers.value = response.data?.answers || []
  } catch (error) {
    ElMessage.error('加载历史答案失败: ' + error.message)
  }
}

const openPersonaDialog = async (browser) => {
  currentPersonaBrowser.value = browser
  personaRequirements.value = ''
  personaResult.value = null
  showPersonaDialog.value = true

  // 加载当前窗口已存在的画像
  try {
    const personaRes = await getPersona(currentTask.value.id, String(browser.id))
    if (personaRes.success && personaRes.data?.persona) {
      personaResult.value = personaRes.data.persona
    }
  } catch {
    // 忽略加载失败，用户可重新生成
  }
}

const submitGeneratePersona = async () => {
  if (!currentPersonaBrowser.value || !currentTask.value) return
  personaGenerating.value = true
  try {
    const response = await generateWindowPersona(
      currentTask.value.id,
      currentPersonaBrowser.value.id,
      personaRequirements.value
    )
    if (response.success) {
      personaResult.value = response.data?.persona || null
      ElMessage.success('画像生成成功')
    } else {
      ElMessage.error(response.message || '画像生成失败')
    }
  } catch (error) {
    ElMessage.error('画像生成失败: ' + error.message)
  } finally {
    personaGenerating.value = false
  }
}

// ========== 自动刷新 ==========

let statusPollTimer = null

const startStatusPoll = () => {
  stopStatusPoll()
  statusPollTimer = setInterval(async () => {
    if (!isDetailPage.value || !currentTask.value) return
    
    // 检查是否有运行中的窗口；自动维持中即使没有运行窗口也要继续轮询（窗口可能正在补开）
    const hasRunningBrowser = (currentTask.value?.browsers || []).some(b => b.status === 'running')
    if (!hasRunningBrowser && !currentTask.value?.keep_running) {
      // 没有运行中的窗口且未在自动维持，停止轮询
      stopStatusPoll()
      return
    }
    
    // 复用 refreshBrowsers 的原地替换逻辑，保证 Vue 响应式正确更新
    await refreshBrowsers()

    const waitingBrowsers = (currentTask.value?.browsers || []).filter(b => b.automation_status === 'waiting_human')
    if (waitingBrowsers.length > 0) {
      // 有窗口需要人工介入，显示消息提醒并尝试弹出介入弹窗
      for (const b of waitingBrowsers) {
        ElMessage.warning({
          message: `窗口 ${b.id} 需要人工介入`,
          duration: 0,
          showClose: true,
        })
      }
      try {
        const pendingRes = await getPendingInterventions()
        const pendingList = pendingRes?.data?.pending || []
        for (const iv of pendingList) {
          if (iv.task_id === currentTask.value.id && !notifiedInterventionIds.value.has(iv.id)) {
            handleHumanIntervention(iv)
            break
          }
        }
      } catch (e) {
        console.error('[TasksView] 获取待处理介入失败:', e)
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
  emit('navigate', 'settings')
}

// ========== 自动化配置 ==========

const openAutomationConfig = (task) => {
  automationConfigTaskId.value = task.id
  automationConfigTaskName.value = task.name
  showAutomationConfig.value = true
}

const onAutomationConfigSaved = () => {
  // 配置保存后无需特殊处理，下次启动时生效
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
    const prevKeep = currentTask.value.keep_running ? 1 : 0
    // 同步任务级标量字段（维持状态、窗口计数、提示信息）
    currentTask.value.keep_running = data.keep_running ? 1 : 0
    currentTask.value.maintain_count = data.maintain_count ?? 1
    currentTask.value.running_windows = data.running_windows ?? 0
    currentTask.value.total_windows = data.total_windows ?? 0
    currentTask.value.error_message = data.error_message || null
    // 维持因环境上限等原因被后端自动停止时给出提示
    if (prevKeep === 1 && currentTask.value.keep_running === 0 && data.error_message) {
      ElMessage.warning({
        message: data.error_message,
        duration: 0,
        showClose: true,
      })
    }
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
  color: var(--el-text-color-secondary);
  margin-bottom: 4px;
}

.provider-banner__value {
  font-size: 18px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.provider-banner__hint {
  margin-top: 6px;
  font-size: 12px;
  color: var(--el-text-color-regular);
}

/* ---- 详情页 ---- */
.detail-page {
  /* 无宽度限制，与上方 banner 保持一致 */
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

/* el-descriptions label 不换行 */
.info-card :deep(.el-descriptions__label) {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex-shrink: 0;
  min-width: 80px;
  max-width: 120px;
}

/* el-descriptions content 换行处理 */
.info-card :deep(.el-descriptions__content) {
  word-break: break-all;
  overflow-wrap: break-word;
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
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}

.form-hint-inline {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-left: 8px;
}

.state-text {
  font-size: 12px;
  color: var(--el-text-color-regular);
}

.persona-result {
  margin-top: 16px;
  padding: 12px;
  background-color: var(--el-fill-color-light);
  border-radius: 4px;
}

.persona-result-title {
  font-weight: 600;
  margin-bottom: 8px;
}

.persona-result pre {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-all;
  font-size: 13px;
}

/* 长链接处理 */
.url-link-wrapper {
  word-break: break-all;
  overflow-wrap: break-word;
  max-width: 100%;
}

.url-link-wrapper :deep(.el-link) {
  display: inline-block;
  max-width: 100%;
  word-break: break-all;
  overflow-wrap: break-word;
}
</style>
