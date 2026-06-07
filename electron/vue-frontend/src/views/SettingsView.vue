<template>
  <div>
    <h2 class="page-title" style="margin-bottom: 16px;">系统配置</h2>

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

    <!-- 系统操作 -->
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
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../utils/api.js'

const settings = ref({ adspower: {}, vlm: {}, llm: {}, app: {} })
const editing = reactive({ adspower: false, vlm: false, llm: false, app: false })
const saving = reactive({ adspower: false, vlm: false, llm: false, app: false })
const restarting = ref(false)
const testing = reactive({ adspower: false })
const adspowerStatus = ref({ text: '', type: '' })

const forms = reactive({
  adspower: { api_url: 'http://localhost:50325', api_key: '', max_profiles: 20, launch_timeout: 120 },
  vlm: { api_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', api_key: '', model: 'qwen3.5-plus' },
  llm: { api_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1', api_key: '', model: 'deepseek-v3.2' },
  app: { http_port: 7898, log_level: 'INFO', max_concurrent_browsers: 5, browser_launch_delay: 2 }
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
      launch_timeout: forms.adspower.launch_timeout
    }
    // 只有用户实际输入了新密钥才提交，避免把 masked 值写回 DB
    const newKey = forms.adspower.api_key.trim()
    if (newKey && !newKey.startsWith('*')) {
      payload.api_key = newKey
    }
    await api('/settings/adspower', {
      method: 'PUT',
      body: JSON.stringify(payload)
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
      body: JSON.stringify({
        api_url: forms.vlm.api_url,
        api_key: forms.vlm.api_key || settings.value.vlm?.api_key,
        model: forms.vlm.model
      })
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
      body: JSON.stringify({
        api_url: forms.llm.api_url,
        api_key: forms.llm.api_key || settings.value.llm?.api_key,
        model: forms.llm.model
      })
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
      body: JSON.stringify({
        http_port: forms.app.http_port,
        log_level: forms.app.log_level,
        max_concurrent_browsers: forms.app.max_concurrent_browsers,
        browser_launch_delay: forms.app.browser_launch_delay
      })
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

onMounted(() => {
  loadSettings()
})

const restartBackend = async () => {
  try {
    await ElMessageBox.confirm(
      '确定要重启后端服务吗？重启期间自动化任务将中断。',
      '重启确认',
      { confirmButtonText: '确认重启', cancelButtonText: '取消', type: 'warning' }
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
          await new Promise(r => setTimeout(r, 2000))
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
  margin-top: 4px;
}
</style>
