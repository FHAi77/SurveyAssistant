<template>
  <div>
    <h2 class="page-title" style="margin-bottom: 16px;">系统配置</h2>

    <!-- 1. 指纹浏览器设置（已升级为可切换） -->
    <el-card style="margin-bottom: 16px;">
      <template #header>
        <div class="card-header">
          <span>指纹浏览器设置</span>
          <el-button type="primary" plain @click="openBrowserSwitchDialog">
            修改/切换浏览器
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
      </el-descriptions>
      <div class="form-hint" style="margin-top: 12px;">
        点击「修改/切换浏览器」可切换类型、修改 API 地址、分组密钥、窗口大小或启动超时等配置。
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
        <el-radio-group v-model="switchForm.provider" class="browser-radio-group">
          <el-radio value="adspower">
            <div class="browser-radio-title">AdsPower Browser</div>
            <div class="browser-radio-desc">
              成熟稳定，支持窗口复用、指纹管理、历史记录。适合长时间运行的自动化任务。
            </div>
          </el-radio>
          <el-radio value="octo_one_time">
            <div class="browser-radio-title">Octo Browser</div>
            <div class="browser-radio-desc">
              每次任务启动全新临时窗口，不保留历史记录，不占用 Profile 数量。
              适合高隔离需求场景。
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
          <el-form-item label="启动超时 (秒)">
            <el-input-number v-model="switchForm.adspower.launch_timeout" :min="10" :max="600" />
            <div class="form-hint">浏览器启动超时时间，超时后弹出详细错误提示并记录日志</div>
          </el-form-item>
          <el-form-item label="窗口宽度比例 (%)">
            <el-input-number v-model="switchForm.adspower.desktop_width_ratio" :min="50" :max="90" />
            <div class="form-hint">按指纹声明的 1920x1080 计算，默认 66.7%（约 1280 宽）</div>
          </el-form-item>
          <el-form-item label="窗口高度比例 (%)">
            <el-input-number v-model="switchForm.adspower.desktop_height_ratio" :min="50" :max="80" />
            <div class="form-hint">按指纹声明的 1920x1080 计算，默认 80%（约 864 高），避免窗口贴近屏幕边缘</div>
          </el-form-item>
          <el-form-item label="WebRTC">
            <el-select v-model="switchForm.adspower.webrtc_mode" style="width: 100%">
              <el-option label="替换（使用代理 IP）" value="ip" />
              <el-option label="禁用（网站拿不到 IP）" value="disabled" />
            </el-select>
            <div class="form-hint">替换：用代理 IP 覆盖真实 WebRTC IP；禁用后网站拿不到任何 IP。仅对新建/重建的环境生效</div>
          </el-form-item>
        </el-form>

        <!-- Octo 配置 -->
        <el-form v-else :model="switchForm" label-width="140px">
          <el-form-item label="本地服务地址" required>
            <el-input v-model="switchForm.octo.api_url" placeholder="http://localhost:58888" />
            <div class="form-hint">Octo 桌面客户端的本地 API 地址，客户端需保持运行</div>
          </el-form-item>
          <el-form-item label="启动超时 (秒)">
            <el-input-number v-model="switchForm.octo.launch_timeout" :min="10" :max="600" />
            <div class="form-hint">浏览器启动超时时间，超时后弹出详细错误提示并记录日志</div>
          </el-form-item>
          <el-form-item label="启动页 URL">
            <el-input
              v-model="switchForm.octo.start_page"
              placeholder="https://ipinfo.io/json"
            />
            <div class="form-hint">
              浏览器启动后默认打开的页面，留空则直接打开任务链接。
              默认为 <code>https://ipinfo.io/json</code>（检测 IP / 代理归属地）
            </div>
          </el-form-item>
          <el-form-item label="窗口宽度比例 (%)">
            <el-input-number v-model="switchForm.octo.desktop_width_ratio" :min="50" :max="90" />
            <div class="form-hint">按 1920x1080 基准计算，默认 66.7%（约 1280 宽）</div>
          </el-form-item>
          <el-form-item label="窗口高度比例 (%)">
            <el-input-number v-model="switchForm.octo.desktop_height_ratio" :min="50" :max="80" />
            <div class="form-hint">按 1920x1080 基准计算，默认 80%（约 864 高）</div>
          </el-form-item>
          <el-form-item label="WebRTC">
            <el-select v-model="switchForm.octo.webrtc_mode" style="width: 100%">
              <el-option label="替换（使用代理 IP）" value="ip" />
              <el-option label="禁用（网站拿不到 IP）" value="disabled" />
            </el-select>
            <div class="form-hint">仅对之后新建的临时会话生效</div>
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

        <div class="form-hint" style="margin-top: 16px;">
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
            <div class="confirm-message">
              <div>即将切换为 <strong>{{ switchForm.provider === 'adspower' ? 'AdsPower Browser' : 'Octo Browser' }}</strong></div>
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
            <template v-else>
              <el-button
                type="primary"
                @click="saveConfigOnly"
                :loading="savingConfig"
              >
                保存配置
              </el-button>
              <el-button
                type="warning"
                @click="confirmBrowserSwitch"
                :loading="switching"
              >
                确认切换
              </el-button>
            </template>
          </div>
        </div>
      </template>
    </el-dialog>

    <!-- 3. 阿里百炼大模型配置 -->
    <el-card style="margin-top: 16px;">
      <template #header>
        <div class="card-header">
          <span>阿里百炼大模型配置</span>
          <el-button @click="toggleEdit('dashscope')">{{ editing.dashscope ? '取消' : '编辑' }}</el-button>
        </div>
      </template>
      <div v-if="!editing.dashscope">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="API 地址">{{ settings.dashscope?.api_url || '-' }}</el-descriptions-item>
          <el-descriptions-item label="API Key">{{ settings.dashscope?.api_key_masked || (settings.dashscope?.api_key ? '********' : '未配置') }}</el-descriptions-item>
          <el-descriptions-item label="VLM 模型（视觉）">{{ settings.dashscope?.vlm_model || 'qwen3.5-plus' }}</el-descriptions-item>
          <el-descriptions-item label="LLM 模型（画像）">{{ settings.dashscope?.llm_model || 'deepseek-v3.2' }}</el-descriptions-item>
        </el-descriptions>
      </div>
      <el-form v-else :model="forms.dashscope" label-width="160px">
        <el-form-item label="API 地址">
          <el-input v-model="forms.dashscope.api_url" />
        </el-form-item>
        <el-form-item label="API Key">
          <el-input v-model="forms.dashscope.api_key" type="password" placeholder="输入新的 API Key 以更新" show-password />
          <div class="form-hint">留空则保持原密码</div>
        </el-form-item>
        <el-form-item label="VLM 模型（视觉）">
          <el-input v-model="forms.dashscope.vlm_model" placeholder="qwen3.5-plus" />
          <div class="form-hint">需要一个支持视觉理解的大模型</div>
        </el-form-item>
        <el-form-item label="LLM 模型（画像）">
          <el-input v-model="forms.dashscope.llm_model" placeholder="deepseek-v3.2" />
          <div class="form-hint">多模态或者大语言模型均可</div>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="saveDashscopeSettings" :loading="saving.dashscope">保存</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 4. 上游代理设置 -->
    <el-card style="margin-top: 16px;">
      <template #header>
        <div class="card-header">
          <span>上游代理设置（第一层代理）</span>
          <el-button @click="toggleEdit('upstream_proxy')">{{ editing.upstream_proxy ? '取消' : '编辑' }}</el-button>
        </div>
      </template>
      <div v-if="!editing.upstream_proxy">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="启用状态">
            <el-tag :type="settings.upstream_proxy?.enabled ? 'success' : 'info'">
              {{ settings.upstream_proxy?.enabled ? '已启用' : '已禁用' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="协议">{{ settings.upstream_proxy?.protocol || '-' }}</el-descriptions-item>
          <el-descriptions-item label="代理地址">{{ settings.upstream_proxy?.host || '-' }}:{{ settings.upstream_proxy?.port || '-' }}</el-descriptions-item>
          <el-descriptions-item label="用户名">{{ settings.upstream_proxy?.username || '-' }}</el-descriptions-item>
          <el-descriptions-item label="密码">{{ settings.upstream_proxy?.password ? '已配置' : '-' }}</el-descriptions-item>
        </el-descriptions>
        <div class="form-hint" style="margin-top: 12px;">
          第一层代理用于连接外网/提供商代理。启用后，任务中配置的代理将通过此本地代理进行双层转发。<br/>
          第二层代理请在「代理管理」中配置，并在任务中选择使用。
        </div>
      </div>
      <el-form v-else :model="forms.upstream_proxy" label-width="150px">
        <el-form-item label="启用上游代理">
          <el-switch v-model="forms.upstream_proxy.enabled" />
          <div class="form-hint">启用后，任务代理流量将通过此本地代理进行双层转发</div>
        </el-form-item>

        <el-form-item label="协议类型">
          <el-select v-model="forms.upstream_proxy.protocol" style="width: 100%">
            <el-option label="SOCKS5" value="socks5" />
          </el-select>
          <div class="form-hint">目前仅支持 SOCKS5 协议</div>
        </el-form-item>
        <el-form-item label="代理地址">
          <el-input v-model="forms.upstream_proxy.host" placeholder="如：127.0.0.1" />
          <div class="form-hint">本地代理地址，用于连接外网/提供商代理</div>
        </el-form-item>
        <el-form-item label="代理端口">
          <el-input-number v-model="forms.upstream_proxy.port" :min="1" :max="65535" />
          <div class="form-hint">通常为 1080</div>
        </el-form-item>
        <el-form-item label="用户名">
          <el-input v-model="forms.upstream_proxy.username" placeholder="可选" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="forms.upstream_proxy.password" type="password" placeholder="可选" show-password />
        </el-form-item>

        <el-form-item>
          <el-button type="primary" @click="saveUpstreamProxySettings" :loading="saving.upstream_proxy">保存</el-button>
          <el-button @click="testUpstreamProxy" :loading="testing.upstream_proxy" style="margin-left: 8px;">
            测试连接
          </el-button>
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
        <span class="restart-hint">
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

const settings = ref({ active_browser: {}, dashscope: {}, app: {}, upstream_proxy: {} })
const editing = reactive({ dashscope: false, app: false, upstream_proxy: false })
const saving = reactive({ dashscope: false, app: false, upstream_proxy: false })
const restarting = ref(false)
const testing = reactive({ browser: false, upstream_proxy: false })

// ── 当前浏览器状态（computed）──────────────────────────────────────────────────

const browserProviderLabel = computed(() => {
  const provider = settings.value.active_browser?.provider
  if (provider === 'octo_one_time') return 'Octo Browser'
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
const savingConfig = ref(false)
const testResult = ref(null)

const switchForm = reactive({
  provider: 'adspower',
  adspower: {
    api_url: 'http://localhost:50325',
    api_key: '',
    launch_timeout: 120,
    desktop_width_ratio: 66.7,
    desktop_height_ratio: 80,
    webrtc_mode: 'ip',
  },
  octo: {
    api_url: 'http://localhost:58888',
    launch_timeout: 60,
    start_page: 'https://ipinfo.io/json',
    desktop_width_ratio: 66.7,
    desktop_height_ratio: 80,
    webrtc_mode: 'ip',
  },
})

const canProceedStep = computed(() => {
  if (switchStep.value === 1) return !!switchForm.provider
  if (switchStep.value === 2) {
    if (switchForm.provider === 'adspower') {
      return !!switchForm.adspower.api_url.trim()
    }
    return !!switchForm.octo.api_url.trim()
  }
  return true
})

const openBrowserSwitchDialog = () => {
  // 初始化：若当前已是某 provider，预填其配置
  const current = settings.value.active_browser
  switchForm.provider = current?.provider || 'adspower'
  if (current?.provider === 'adspower') {
    const cfg = current.connection_config || {}
    const launchCfg = current.default_launch_config || {}
    switchForm.adspower.api_url = cfg.api_url || 'http://localhost:50325'
    switchForm.adspower.api_key = cfg.api_key || ''
    switchForm.adspower.launch_timeout = cfg.launch_timeout || 120
    switchForm.adspower.desktop_width_ratio = launchCfg.desktop_width_ratio || 66.7
    switchForm.adspower.desktop_height_ratio = launchCfg.desktop_height_ratio || 80
    switchForm.adspower.webrtc_mode = launchCfg.webrtc_mode === 'disabled' ? 'disabled' : 'ip'
  } else if (current?.provider === 'octo_one_time') {
    const cfg = current.connection_config || {}
    const launchCfg = current.default_launch_config || {}
    switchForm.octo.api_url = cfg.api_url || 'http://localhost:58888'
    switchForm.octo.launch_timeout = cfg.launch_timeout || 60
    switchForm.octo.start_page = launchCfg.start_page || 'https://ipinfo.io/json'
    switchForm.octo.desktop_width_ratio = launchCfg.desktop_width_ratio || 66.7
    switchForm.octo.desktop_height_ratio = launchCfg.desktop_height_ratio || 80
    switchForm.octo.webrtc_mode = launchCfg.webrtc_mode === 'disabled' ? 'disabled' : 'ip'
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
      launch_timeout: switchForm.adspower.launch_timeout,
    }
  }
  return {
    api_url: switchForm.octo.api_url,
    launch_timeout: switchForm.octo.launch_timeout,
  }
}

const buildDefaultLaunchConfig = () => {
  if (switchForm.provider === 'adspower') {
    return {
      desktop_width_ratio: switchForm.adspower.desktop_width_ratio,
      desktop_height_ratio: switchForm.adspower.desktop_height_ratio,
      webrtc_mode: switchForm.adspower.webrtc_mode,
    }
  }
  return {
    debug_port: true,
    start_page: switchForm.octo.start_page || '',
    desktop_width_ratio: switchForm.octo.desktop_width_ratio,
    desktop_height_ratio: switchForm.octo.desktop_height_ratio,
    webrtc_mode: switchForm.octo.webrtc_mode,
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
        ? `AdsPower 服务响应正常，超时时间：${switchForm.adspower.launch_timeout}秒`
        : `Octo 桌面客户端已连接，超时时间：${switchForm.octo.launch_timeout}秒`,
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
    if (!resp.success) {
      ElMessage.error(data.message || resp.message || '切换失败')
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

const saveConfigOnly = async () => {
  savingConfig.value = true
  try {
    const resp = await api('/settings/active-browser/config-only', {
      method: 'PUT',
      _body: {
        provider: switchForm.provider,
        connection_config: buildConnectionConfig(),
        default_launch_config: buildDefaultLaunchConfig(),
      },
    })
    const data = resp.data || {}
    if (!resp.success) {
      ElMessage.error(data.message || resp.message || '保存失败')
      return
    }
    ElMessage.success('配置已保存')
    switchDialogVisible.value = false
    await loadSettings()
  } catch (err) {
    ElMessage.error('保存失败：' + (err.message || '未知错误'))
  } finally {
    savingConfig.value = false
  }
}

// ── 其他设置相关 ──────────────────────────────────────────────────────────────

const forms = reactive({
  dashscope: {
    api_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    api_key: '',
    vlm_model: 'qwen3.5-plus',
    llm_model: 'deepseek-v3.2',
  },
  app: { http_port: 7898, log_level: 'INFO', max_concurrent_browsers: 5, browser_launch_delay: 2 },
  upstream_proxy: {
    enabled: false,
    protocol: 'socks5',
    host: '127.0.0.1',
    port: 1080,
    username: '',
    password: '',
  },
})

const loadSettings = async () => {
  try {
    const response = await api('/settings')
    settings.value = response.data || {}
    if (settings.value.dashscope) Object.assign(forms.dashscope, settings.value.dashscope)
    if (settings.value.app) Object.assign(forms.app, settings.value.app)
    if (settings.value.upstream_proxy) Object.assign(forms.upstream_proxy, settings.value.upstream_proxy)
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

const saveDashscopeSettings = async () => {
  saving.dashscope = true
  try {
    await api('/settings/dashscope', {
      method: 'PUT',
      _body: {
        api_url: forms.dashscope.api_url,
        api_key: forms.dashscope.api_key || settings.value.dashscope?.api_key,
        vlm_model: forms.dashscope.vlm_model,
        llm_model: forms.dashscope.llm_model,
      },
    })
    ElMessage.success('阿里百炼配置已保存')
    editing.dashscope = false
    loadSettings()
  } catch (error) {
    ElMessage.error('保存失败: ' + error.message)
  } finally {
    saving.dashscope = false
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

const saveUpstreamProxySettings = async () => {
  saving.upstream_proxy = true
  try {
    await api('/settings/upstream-proxy', {
      method: 'PUT',
      _body: {
        enabled: forms.upstream_proxy.enabled,
        protocol: forms.upstream_proxy.protocol,
        host: forms.upstream_proxy.host,
        port: forms.upstream_proxy.port,
        username: forms.upstream_proxy.username,
        password: forms.upstream_proxy.password,
      },
    })
    ElMessage.success('上游代理配置已保存')
    editing.upstream_proxy = false
    loadSettings()
  } catch (error) {
    ElMessage.error('保存失败: ' + error.message)
  } finally {
    saving.upstream_proxy = false
  }
}

const testUpstreamProxy = async () => {
  testing.upstream_proxy = true
  try {
    const resp = await api('/settings/upstream-proxy/test', {
      method: 'POST',
    })
    const data = resp.data || {}
    if (data.connected) {
      ElMessage.success(`上游代理连接成功！出口IP: ${data.exit_ip}`)
    } else {
      ElMessage.error(`上游代理连接失败: ${data.message}`)
    }
  } catch (error) {
    ElMessage.error('测试失败: ' + error.message)
  } finally {
    testing.upstream_proxy = false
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
  color: var(--el-text-color-secondary);
  line-height: 1.5;
  margin-top: 4px;
}

.confirm-message {
  color: var(--el-text-color-regular);
  font-size: 14px;
  line-height: 1.8;
}

.restart-hint {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}

.browser-radio-group {
  display: flex;
  flex-direction: column;
  gap: 12px;
  width: 100%;
}

.browser-radio-group :deep(.el-radio) {
  display: flex;
  align-items: flex-start;
  height: auto;
  padding: 12px 16px;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  width: 100%;
  margin: 0;
  transition: border-color 0.2s, background-color 0.2s;
}

.browser-radio-group :deep(.el-radio:hover) {
  border-color: #409eff;
  background-color: #f0f7ff;
}

.browser-radio-group :deep(.el-radio.is-checked) {
  border-color: #409eff;
  background-color: #f0f7ff;
}

.browser-radio-group :deep(.el-radio__label) {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  white-space: normal;
}

.browser-radio-group :deep(.el-radio__label .browser-radio-title) {
  font-weight: 600;
  font-size: 15px;
  line-height: 1.5;
  white-space: normal;
}

.browser-radio-group :deep(.el-radio__label .browser-radio-desc) {
  color: var(--el-text-color-secondary);
  font-size: 13px;
  line-height: 1.6;
  white-space: normal;
  word-break: break-word;
}
</style>
