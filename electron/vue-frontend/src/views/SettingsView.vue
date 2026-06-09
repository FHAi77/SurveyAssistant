<template>
  <div>
    <h2 class="page-title" style="margin-bottom: 16px;">系统配置</h2>

    <!-- 1. 指纹浏览器设置（已升级为可切换） -->
    <el-card style="margin-bottom: 16px;">
      <template #header>
        <div class="card-header">
          <span>指纹浏览器设置</span>
          <el-button type="primary" plain @click="openBrowserSwitchDialog">
            重新选择浏览器
          </el-button>
        </div>
      </template>
      <el-descriptions :column="2" border>
        <el-descriptions-item label="当前指纹浏览器">
          <el-tag :type="currentProviderTagType">{{ browserProviderLabel }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="连接状态">
          <el-tag :type="browserHealthTagType">{{ browserHealthText }}</el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="API 地址">
          {{ settings.active_browser?.connection_config?.api_url || '-' }}
        </el-descriptions-item>
        <el-descriptions-item label="默认启动策略">
          {{ settings.active_browser?.default_launch_config?.delete_cache === false ? '保留缓存' : '默认清理缓存' }}
        </el-descriptions-item>
      </el-descriptions>
      <div class="form-hint" style="margin-top: 12px;">
        全局单浏览器模式：系统一次只启用一种指纹浏览器，任务统一继承此配置。
        如需更换，请点击「重新选择浏览器」。
      </div>
    </el-card>

    <!-- 浏览器切换弹窗 -->
    <el-dialog
      v-model="switchDialogVisible"
      title="切换指纹浏览器"
      width="560px"
      :close-on-click-modal="switchStep === 1"
    >
      <!-- 步骤指示器 -->
      <el-steps :active="switchStep - 1" finish-status="success" style="margin-bottom: 24px;">
        <el-step title="选择浏览器" />
        <el-step title="填写配置" />
        <el-step title="测试连接" />
        <el-step title="确认切换" />
      </el-steps>

      <!-- 步骤1：选择浏览器类型 -->
      <div v-if="switchStep === 1">
        <el-radio-group v-model="switchForm.provider" style="display: flex; flex-direction: column; gap: 12px; width: 100%;">
          <el-radio value="adspower" style="height: auto; padding: 12px 16px; border: 1px solid #dcdfe6; border-radius: 4px; width: 100%;">
            <div>
              <div style="font-weight: 600; font-size: 15px;">AdsPower Browser</div>
              <div style="color: #909399; font-size: 13px; margin-top: 4px;">
                成熟稳定，支持窗口复用、指纹管理、历史记录。适合长时间运行的自动化任务。
              </div>
            </div>
          </el-radio>
          <el-radio value="octo_one_time" style="height: auto; padding: 12px 16px; border: 1px solid #dcdfe6; border-radius: 4px; width: 100%;">
            <div>
              <div style="font-weight: 600; font-size: 15px;">Octo Browser（一次性窗口）</div>
              <div style="color: #909399; font-size: 13px; margin-top: 4px;">
                每次任务启动全新临时窗口，不保留历史记录，不占用 Profile 数量。
                适合高隔离需求场景。
              </div>
            </div>
          </el-radio>
        </el-radio-group>
      </div>

      <!-- 步骤2：填写配置 -->
      <div v-if="switchStep === 2">
        <!-- AdsPower 配置 -->
        <el-form v-if="switchForm.provider === 'adspower'" :model="switchForm" label-width="140px">
          <el-form-item label="API 地址" required>
            <el-input v-model="switchForm.adspower.api_url" placeholder="http://localhost:50325" />
          </el-form-item>
          <el-form-item label="分组密钥">
            <el-input
              v-model="switchForm.adspower.api_key"
              type="password"
              placeholder="留空则不使用认证"
              show-password
            />
          </el-form-item>
          <el-form-item label="最大 Profile 数">
            <el-input-number v-model="switchForm.adspower.max_profiles" :min="1" :max="100" />
          </el-form-item>
          <el-form-item label="启动超时 (秒)">
            <el-input-number v-model="switchForm.adspower.launch_timeout" :min="10" :max="300" />
          </el-form-item>
          <el-form-item label="默认清理缓存">
            <el-switch v-model="switchForm.adspower.delete_cache" />
            <div class="form-hint">关闭后浏览器将保留上次会话的缓存和 cookies</div>
          </el-form-item>
          <el-form-item label="无头模式">
            <el-switch v-model="switchForm.adspower.headless" />
            <div class="form-hint">开启后浏览器将在后台运行，无可视化窗口</div>
          </el-form-item>
        </el-form>

        <!-- Octo 配置 -->
        <el-form v-else :model="switchForm" label-width="140px">
          <el-form-item label="本地服务地址" required>
            <el-input v-model="switchForm.octo.api_url" placeholder="http://localhost:58888" />
            <div class="form-hint">Octo 桌面客户端的本地 API 地址，客户端需保持运行</div>
          </el-form-item>
          <el-form-item label="账号邮箱" required>
            <el-input v-model="switchForm.octo.email" placeholder="your@email.com" />
          </el-form-item>
          <el-form-item label="API Token" required>
            <el-input
              v-model="switchForm.octo.api_token"
              type="password"
              placeholder="在 Octo 控制台获取"
              show-password
            />
            <div class="form-hint">
              登录 <a href="https://octobrowser.net/client.php" target="_blank" style="color: #409eff;">Octo 控制台</a>
              → API → 获取 Token
            </div>
          </el-form-item>
          <el-form-item label="国家代理策略">
            <el-select v-model="switchForm.octo.country_strategy" style="width: 100%;">
              <el-option value="ip" label="跟随 IP（根据代理自动设置）" />
              <el-option value="custom" label="自定义（advanced）" />
            </el-select>
            <div class="form-hint">语言、时区、地理位置默认跟随代理 IP 自动匹配</div>
          </el-form-item>
          <el-form-item label="无头模式">
            <el-switch v-model="switchForm.octo.headless" />
          </el-form-item>
          <el-form-item label="无头模式">
            <el-switch v-model="switchForm.octo.debug_port" />
            <div class="form-hint">开启后返回 debug_port，用于自动化调试</div>
          </el-form-item>
        </el-form>
      </div>

      <!-- 步骤3：测试连接 -->
      <div v-if="switchStep === 3">
        <div style="text-align: center; padding: 20px 0;">
          <el-button
            type="primary"
            size="large"
            @click="testNewBrowserConnection"
            :loading="testing.browser"
            style="min-width: 160px;"
          >
            {{ testing.browser ? '测试中…' : '测试连接' }}
          </el-button>
        </div>

        <!-- 测试结果 -->
        <div v-if="testResult" style="margin-top: 16px;">
          <el-alert
            :title="testResult.message"
            :type="testResult.ok ? 'success' : 'error'"
            :description="testResult.details"
            show-icon
            :closable="false"
          />
        </div>

        <div class="form-hint" style="margin-top: 16px; color: #909399;">
          测试成功后即可切换。若测试失败请检查配置后重试，或暂时保留当前配置。
        </div>
      </div>

      <!-- 步骤4：确认切换 -->
      <div v-if="switchStep === 4">
        <el-result
          icon="warning"
          title="确认切换指纹浏览器？"
        >
          <template #sub-title>
            <div style="color: #606266; font-size: 14px; line-height: 1.8;">
              <div>即将切换为 <strong>{{ switchForm.provider === 'adspower' ? 'AdsPower Browser' : 'Octo（一次性）' }}</strong></div>
              <div style="margin-top: 6px;">
                切换后，新启动的任务将使用新的浏览器。<br />
                历史运行记录不受影响。
              </div>
            </div>
          </template>
        </el-result>

        <el-alert
          type="warning"
          :closable="false"
          show-icon
          style="margin-top: 16px;"
        >
          <template #title>
            <span>重要提示</span>
          </template>
          <template #default>
            <ul style="margin: 6px 0 0 16px; padding: 0;">
              <li>切换只影响新启动的任务</li>
              <li>正在运行的任务不受影响</li>
              <li>如有运行中的任务，系统将拒绝切换</li>
            </ul>
          </template>
        </el-alert>
      </div>

      <!-- 弹窗底部按钮 -->
      <template #footer>
        <div style="display: flex; justify-content: space-between; align-items: center;">
          <el-button v-if="switchStep > 1" @click="switchStep--">上一步</el-button>
          <div style="flex: 1;" v-else />
          <div style="display: flex; gap: 8px;">
            <el-button @click="switchDialogVisible = false">取消</el-button>
            <el-button
              v-if="switchStep < 4"
              type="primary"
              @click="nextSwitchStep"
              :disabled="!canProceedStep"
            >
              下一步
            </el-button>
            <el-button
              v-else
              type="warning"
              @click="confirmBrowserSwitch"
              :loading="switching"
            >
              确认切换
            </el-button>
          </div>
        </div>
      </template>
    </el-dialog>

    <!-- 2. AdsPower Browser 配置（保留原有功能） -->
    <el-card>
      <template #header>
        <div class="card-header">
          <span>AdsPower Browser 配置</span>
          <el-button @click="toggleEdit('adspower')">{{ editing.adspower ? '取消' : '编辑' }}</el-button>
        </div>
      </template>
      <div v-if="!editing.adspower">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="API 地址">{{ settings.adspower?.api_url || 'http://localhost:50325' }}</el-descriptions-item>
          <el-descriptions-item label="分组密钥">{{ settings.adspower?.api_key ? '********' : '未配置' }}</el-descriptions-item>
          <el-descriptions-item label="最大 Profile 数">{{ settings.adspower?.max_profiles || 20 }}</el-descriptions-item>
          <el-descriptions-item label="启动超时">{{ settings.adspower?.launch_timeout || 120 }} 秒</el-descriptions-item>
        </el-descriptions>
        <div style="margin-top: 16px;">
          <el-button type="primary" @click="testAdsPowerConnection" :loading="testing.adspower">检查连接</el-button>
          <el-tag v-if="adspowerStatus.text" :type="adspowerStatus.type" style="margin-left: 12px;">{{ adspowerStatus.text }}</el-tag>
        </div>
      </div>
      <el-form v-else :model="forms.adspower" label-width="150px">
        <el-form-item label="API 地址">
          <el-input v-model="forms.adspower.api_url" placeholder="http://localhost:50325" />
          <div class="form-hint">AdsPower Browser 的 Local API 地址，确保服务已启动</div>
        </el-form-item>
        <el-form-item label="分组密钥">
          <el-input v-model="forms.adspower.api_key" type="password" placeholder="输入分组密钥（可选）" show-password />
          <div class="form-hint">AdsPower Browser 分组密钥，不填则不使用认证</div>
        </el-form-item>
        <el-form-item label="最大 Profile 数">
          <el-input-number v-model="forms.adspower.max_profiles" :min="1" :max="100" />
        </el-form-item>
        <el-form-item label="启动超时 (秒)">
          <el-input-number v-model="forms.adspower.launch_timeout" :min="10" :max="300" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="saveAdsPowerSettings" :loading="saving.adspower">保存</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 3. VLM 配置 -->
    <el-card style="margin-top: 16px;">
      <template #header>
        <div class="card-header">
          <span>VLM 配置 (阿里百炼)</span>
          <el-button @click="toggleEdit('vlm')">{{ editing.vlm ? '取消' : '编辑' }}</el-button>
        </div>
      </template>
      <div v-if="!editing.vlm">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="API 地址">{{ settings.vlm?.api_url || '-' }}</el-descriptions-item>
          <el-descriptions-item label="API Key">{{ settings.vlm?.api_key_masked || (settings.vlm?.api_key ? '********' : '未配置') }}</el-descriptions-item>
          <el-descriptions-item label="模型">{{ settings.vlm?.model || 'qwen3.5-plus' }}</el-descriptions-item>
        </el-descriptions>
      </div>
      <el-form v-else :model="forms.vlm" label-width="150px">
        <el-form-item label="API 地址">
          <el-input v-model="forms.vlm.api_url" />
        </el-form-item>
        <el-form-item label="API Key">
          <el-input v-model="forms.vlm.api_key" type="password" placeholder="输入新的 API Key 以更新" show-password />
          <div class="form-hint">留空则保持原密码</div>
        </el-form-item>
        <el-form-item label="模型名称">
          <el-input v-model="forms.vlm.model" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="saveVlmSettings" :loading="saving.vlm">保存</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 4. LLM 配置 -->
    <el-card style="margin-top: 16px;">
      <template #header>
        <div class="card-header">
          <span>LLM 配置 (阿里百炼 - 画像生成)</span>
          <el-button @click="toggleEdit('llm')">{{ editing.llm ? '取消' : '编辑' }}</el-button>
        </div>
      </template>
      <div v-if="!editing.llm">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="API 地址">{{ settings.llm?.api_url || '-' }}</el-descriptions-item>
          <el-descriptions-item label="API Key">{{ settings.llm?.api_key_masked || (settings.llm?.api_key ? '********' : '未配置') }}</el-descriptions-item>
          <el-descriptions-item label="模型">{{ settings.llm?.model || 'deepseek-v3.2' }}</el-descriptions-item>
        </el-descriptions>
      </div>
      <el-form v-else :model="forms.llm" label-width="150px">
        <el-form-item label="API 地址">
          <el-input v-model="forms.llm.api_url" />
        </el-form-item>
        <el-form-item label="API Key">
          <el-input v-model="forms.llm.api_key" type="password" placeholder="输入新的 API Key 以更新" show-password />
          <div class="form-hint">留空则保持原密码</div>
        </el-form-item>
        <el-form-item label="模型名称">
          <el-input v-model="forms.llm.model" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="saveLlmSettings" :loading="saving.llm">保存</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 5. 应用设置 -->
    <el-card style="margin-top: 16px;">
      <template #header>
        <div class="card-header">
          <span>应用设置</span>
          <el-button @click="toggleEdit('app')">{{ editing.app ? '取消' : '编辑' }}</el-button>
        </div>
      </template>
      <div v-if="!editing.app">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="HTTP 服务端口">{{ settings.app?.http_port || 7898 }}</el-descriptions-item>
          <el-descriptions-item label="日志级别">{{ settings.app?.log_level || 'INFO' }}</el-descriptions-item>
          <el-descriptions-item label="最大并发浏览器">{{ settings.app?.max_concurrent_browsers || 5 }}</el-descriptions-item>
          <el-descriptions-item label="浏览器启动间隔">{{ settings.app?.browser_launch_delay || 2 }} 秒</el-descriptions-item>
        </el-descriptions>
      </div>
      <el-form v-else :model="forms.app" label-width="150px">
        <el-form-item label="HTTP 服务端口">
          <el-input-number v-model="forms.app.http_port" :min="1024" :max="65535" />
        </el-form-item>
        <el-form-item label="日志级别">
          <el-select v-model="forms.app.log_level" style="width: 100%">
            <el-option label="DEBUG" value="DEBUG" />
            <el-option label="INFO" value="INFO" />
            <el-option label="WARNING" value="WARNING" />
            <el-option label="ERROR" value="ERROR" />
          </el-select>
        </el-form-item>
        <el-form-item label="最大并发浏览器数">
          <el-input-number v-model="forms.app.max_concurrent_browsers" :min="1" :max="50" />
        </el-form-item>
        <el-form-item label="浏览器启动间隔 (秒)">
          <el-input-number v-model="forms.app.browser_launch_delay" :min="0" :max="60" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="saveAppSettings" :loading="saving.app">保存</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 6. 系统操作 -->
    <el-card style="margin-top: 16px;">
      <template #header>
        <span>系统操作</span>
      </template>
      <div style="display: flex; align-items: center; gap: 16px;">
        <el-button
          type="danger"
          @click="restartBackend"
          :loading="restarting"
          :disabled="restarting"
        >
          重启后端服务
        </el-button>
        <span style="font-size: 13px; color: #909399;">
          重启期间自动化任务将中断，重启后自动重连。
        </span>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../utils/api.js'

const settings = ref({ active_browser: {}, adspower: {}, vlm: {}, llm: {}, app: {} })
const editing = reactive({ adspower: false, vlm: false, llm: false, app: false })
const saving = reactive({ adspower: false, vlm: false, llm: false, app: false })
const restarting = ref(false)
const testing = reactive({ adspower: false, browser: false })
const adspowerStatus = ref({ text: '', type: '' })

// ── 当前浏览器状态（computed）──────────────────────────────────────────────────

const browserProviderLabel = computed(() => {
  const provider = settings.value.active_browser?.provider
  if (provider === 'octo_one_time') return 'Octo（一次性）'
  return 'AdsPower'
})
const currentProviderTagType = computed(() => {
  return settings.value.active_browser?.provider === 'octo_one_time' ? 'warning' : 'primary'
})
const browserHealthText = computed(() => settings.value.active_browser?.last_healthcheck_message || '未检查')
const browserHealthTagType = computed(() => {
  const status = settings.value.active_browser?.last_healthcheck_status
  if (status === 'healthy') return 'success'
  if (status === 'unhealthy') return 'danger'
  return 'info'
})

// ── 浏览器切换弹窗状态 ────────────────────────────────────────────────────────

const switchDialogVisible = ref(false)
const switchStep = ref(1)
const switching = ref(false)
const testResult = ref(null)

const switchForm = reactive({
  provider: 'adspower',
  adspower: {
    api_url: 'http://localhost:50325',
    api_key: '',
    max_profiles: 20,
    launch_timeout: 120,
    delete_cache: true,
    headless: false,
  },
  octo: {
    api_url: 'http://localhost:58888',
    email: '',
    api_token: '',
    country_strategy: 'ip',
    headless: false,
    debug_port: true,
  },
})

const canProceedStep = computed(() => {
  if (switchStep.value === 1) return !!switchForm.provider
  if (switchStep.value === 2) {
    if (switchForm.provider === 'adspower') {
      return !!switchForm.adspower.api_url.trim()
    }
    return !!(
      switchForm.octo.api_url.trim() &&
      switchForm.octo.email.trim() &&
      switchForm.octo.api_token.trim()
    )
  }
  return true
})

const openBrowserSwitchDialog = () => {
  // 初始化：若当前已是某 provider，预填其配置
  const current = settings.value.active_browser
  switchForm.provider = current?.provider || 'adspower'
  if (current?.provider === 'adspower') {
    const cfg = current.connection_config || {}
    switchForm.adspower.api_url = cfg.api_url || 'http://localhost:50325'
    switchForm.adspower.api_key = ''
    switchForm.adspower.max_profiles = cfg.max_profiles || 20
    switchForm.adspower.launch_timeout = cfg.launch_timeout || 120
    switchForm.adspower.delete_cache = (current.default_launch_config || {}).delete_cache !== false
    switchForm.adspower.headless = (current.default_launch_config || {}).headless || false
  } else if (current?.provider === 'octo_one_time') {
    const cfg = current.connection_config || {}
    switchForm.octo.api_url = cfg.api_url || 'http://localhost:58888'
    switchForm.octo.email = cfg.email || ''
    switchForm.octo.api_token = ''
    switchForm.octo.country_strategy = cfg.country_strategy || 'ip'
    switchForm.octo.headless = (current.default_launch_config || {}).headless || false
    switchForm.octo.debug_port = (current.default_launch_config || {}).debug_port !== false
  }
  switchStep.value = 1
  testResult.value = null
  switchDialogVisible.value = true
}

const nextSwitchStep = () => {
  if (switchStep.value === 2) {
    // 进入步骤3前先清空旧测试结果
    testResult.value = null
  }
  if (switchStep.value < 4) switchStep.value++
}

const buildConnectionConfig = () => {
  if (switchForm.provider === 'adspower') {
    return {
      api_url: switchForm.adspower.api_url,
      api_key: switchForm.adspower.api_key || '',
      max_profiles: switchForm.adspower.max_profiles,
      launch_timeout: switchForm.adspower.launch_timeout,
    }
  }
  return {
    api_url: switchForm.octo.api_url,
    email: switchForm.octo.email,
    api_token: switchForm.octo.api_token.startsWith('*') ? '' : switchForm.octo.api_token,
    country_strategy: switchForm.octo.country_strategy,
  }
}

const buildDefaultLaunchConfig = () => {
  if (switchForm.provider === 'adspower') {
    return {
      delete_cache: switchForm.adspower.delete_cache,
      headless: switchForm.adspower.headless,
    }
  }
  return {
    headless: switchForm.octo.headless,
    debug_port: switchForm.octo.debug_port,
  }
}

const testNewBrowserConnection = async () => {
  testing.browser = true
  testResult.value = null
  try {
    const resp = await api('/settings/active-browser/test', {
      method: 'POST',
      _body: {
        provider: switchForm.provider,
        connection_config: buildConnectionConfig(),
      },
    })
    const data = resp.data || {}
    testResult.value = {
      ok: data.ok || false,
      message: data.message || (data.ok ? '连接成功' : '连接失败'),
      details: switchForm.provider === 'adspower'
        ? 'AdsPower 服务响应正常'
        : 'Octo 桌面客户端已连接',
    }
  } catch (err) {
    testResult.value = {
      ok: false,
      message: '测试失败',
      details: err.message || '无法连接到后端服务',
    }
  } finally {
    testing.browser = false
  }
}

const confirmBrowserSwitch = async () => {
  switching.value = true
  try {
    const resp = await api('/settings/active-browser', {
      method: 'PUT',
      _body: {
        provider: switchForm.provider,
        connection_config: buildConnectionConfig(),
        default_launch_config: buildDefaultLaunchConfig(),
      },
    })
    const data = resp.data || {}
    if (!data.success) {
      ElMessage.error(data.message || '切换失败')
      return
    }
    ElMessage.success('浏览器切换成功')
    switchDialogVisible.value = false
    await loadSettings()
  } catch (err) {
    ElMessage.error('切换失败：' + (err.message || '未知错误'))
  } finally {
    switching.value = false
  }
}

// ── 其他设置相关 ──────────────────────────────────────────────────────────────

const forms = reactive({
  adspower: { api_url: 'http://localhost:50325', api_key: '', max_profiles: 20, launch_timeout: 120 },
  vlm: { api_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', api_key: '', model: 'qwen3.5-plus' },
  llm: { api_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', api_key: '', model: 'deepseek-v3.2' },
  app: { http_port: 7898, log_level: 'INFO', max_concurrent_browsers: 5, browser_launch_delay: 2 },
})

const loadSettings = async () => {
  try {
    const response = await api('/settings')
    settings.value = response.data || {}
    if (settings.value.adspower) Object.assign(forms.adspower, settings.value.adspower)
    if (settings.value.vlm) Object.assign(forms.vlm, settings.value.vlm)
    if (settings.value.llm) Object.assign(forms.llm, settings.value.llm)
    if (settings.value.app) Object.assign(forms.app, settings.value.app)
  } catch (error) {
    ElMessage.error('加载设置失败: ' + error.message)
  }
}

const toggleEdit = (section) => {
  editing[section] = !editing[section]
  if (editing[section] && settings.value[section]) {
    Object.assign(forms[section], settings.value[section])
  }
}

const testAdsPowerConnection = async () => {
  testing.adspower = true
  adspowerStatus.value = { text: '检查中...', type: 'info' }
  try {
    const response = await api('/settings/adspower/test', { method: 'POST' })
    if (response.data?.connected) {
      adspowerStatus.value = { text: '✓ 已连接', type: 'success' }
    } else {
      adspowerStatus.value = { text: '✗ ' + (response.data?.message || '连接失败'), type: 'danger' }
    }
  } catch (error) {
    adspowerStatus.value = { text: '✗ 连接失败', type: 'danger' }
  } finally {
    testing.adspower = false
  }
}

const saveAdsPowerSettings = async () => {
  saving.adspower = true
  try {
    const payload = {
      api_url: forms.adspower.api_url,
      max_profiles: forms.adspower.max_profiles,
      launch_timeout: forms.adspower.launch_timeout,
    }
    const newKey = forms.adspower.api_key.trim()
    if (newKey && !newKey.startsWith('*')) {
      payload.api_key = newKey
    }
    await api('/settings/adspower', {
      method: 'PUT',
      _body: payload,
    })
    ElMessage.success('AdsPower Browser 配置已保存')
    editing.adspower = false
    loadSettings()
  } catch (error) {
    ElMessage.error('保存失败: ' + error.message)
  } finally {
    saving.adspower = false
  }
}

const saveVlmSettings = async () => {
  saving.vlm = true
  try {
    await api('/settings/vlm', {
      method: 'PUT',
      _body: {
        api_url: forms.vlm.api_url,
        api_key: forms.vlm.api_key || settings.value.vlm?.api_key,
        model: forms.vlm.model,
      },
    })
    ElMessage.success('VLM 配置已保存')
    editing.vlm = false
    loadSettings()
  } catch (error) {
    ElMessage.error('保存失败: ' + error.message)
  } finally {
    saving.vlm = false
  }
}

const saveLlmSettings = async () => {
  saving.llm = true
  try {
    await api('/settings/llm', {
      method: 'PUT',
      _body: {
        api_url: forms.llm.api_url,
        api_key: forms.llm.api_key || settings.value.llm?.api_key,
        model: forms.llm.model,
      },
    })
    ElMessage.success('LLM 配置已保存')
    editing.llm = false
    loadSettings()
  } catch (error) {
    ElMessage.error('保存失败: ' + error.message)
  } finally {
    saving.llm = false
  }
}

const saveAppSettings = async () => {
  saving.app = true
  try {
    await api('/settings/app', {
      method: 'PUT',
      _body: {
        http_port: forms.app.http_port,
        log_level: forms.app.log_level,
        max_concurrent_browsers: forms.app.max_concurrent_browsers,
        browser_launch_delay: forms.app.browser_launch_delay,
      },
    })
    ElMessage.success('应用设置已保存')
    editing.app = false
    loadSettings()
  } catch (error) {
    ElMessage.error('保存失败: ' + error.message)
  } finally {
    saving.app = false
  }
}

const restartBackend = async () => {
  try {
    await ElMessageBox.confirm(
      '确定要重启后端服务吗？重启期间自动化任务将中断。',
      '重启确认',
      { confirmButtonText: '确认重启', cancelButtonText: '取消', type: 'warning' },
    )
  } catch {
    return
  }

  restarting.value = true
  try {
    const res = await api('/restart', { method: 'POST' })
    if (res.success) {
      ElMessage.info('后端正在重启，请稍候...')
      setTimeout(async () => {
        for (let i = 0; i < 20; i++) {
          await new Promise((r) => setTimeout(r, 2000))
          try {
            await api('/health')
            ElMessage.success('后端已重启并重新连接')
            break
          } catch {
            // 继续等待
          }
        }
        restarting.value = false
      }, 3000)
    }
  } catch (error) {
    ElMessage.error('重启请求失败: ' + (error.message || '未知错误'))
    restarting.value = false
  }
}

onMounted(() => {
  loadSettings()
})
</script>

<style scoped>
.page-title {
  font-size: 20px;
  font-weight: 500;
  margin: 0;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.form-hint {
  font-size: 12px;
  color: #909399;
  line-height: 1.5;
  margin-top: 4px;
}
</style>
