<template>
  <div class="license-container">
    <h2 class="page-title" style="margin-bottom: 24px;">授权管理</h2>

    <!-- 授权状态卡片 -->
    <div class="license-card">
      <h3 class="license-title">软件授权</h3>
      <p class="license-subtitle">管理您的软件授权许可</p>

      <!-- 已激活状态 -->
      <div v-if="licenseInfo.is_activated" class="license-status activated">
        <el-icon class="license-status-icon" color="#52c41a" :size="48"><CircleCheckFilled /></el-icon>
        <div class="license-status-title" style="color: #52c41a;">已激活</div>
        <div class="license-status-desc">
          授权有效期至: {{ formatDateTime(licenseInfo.expire_at) }}
          <span v-if="!licenseInfo.is_expired && licenseInfo.days_remaining > 0" style="color: #52c41a; margin-left: 8px;">({{ licenseInfo.days_remaining }} 天剩余)</span>
          <span v-else style="color: #ff4d4f; margin-left: 8px;">({{ licenseInfo.is_expired ? '已过期' : '即将到期' }})</span>
        </div>
      </div>

      <!-- 试用状态 -->
      <div v-else-if="licenseInfo.license_type === 'trial'" class="license-status trial">
        <el-icon class="license-status-icon" color="#1890ff" :size="48"><Timer /></el-icon>
        <div class="license-status-title" style="color: #1890ff;">试用中</div>
        <div class="license-status-desc">
          试用有效期至: {{ formatDateTime(licenseInfo.expire_at) }}
          <span v-if="!licenseInfo.is_expired && licenseInfo.days_remaining > 0" style="color: #1890ff; margin-left: 8px;">({{ licenseInfo.days_remaining }} 天剩余)</span>
          <span v-else style="color: #ff4d4f; margin-left: 8px;">({{ licenseInfo.is_expired ? '已过期' : '即将到期' }})</span>
        </div>
      </div>

      <!-- 未激活/过期状态 -->
      <div v-else class="license-status expired">
        <el-icon class="license-status-icon" color="#ff4d4f" :size="48"><CircleCloseFilled /></el-icon>
        <div class="license-status-title" style="color: #ff4d4f;">未激活</div>
        <div class="license-status-desc">请购买授权码激活软件</div>
      </div>

      <!-- 授权信息详情 -->
      <div class="license-info-grid" style="margin-bottom: 24px;">
        <div class="license-info-item">
          <div class="license-info-label">授权类型</div>
          <div class="license-info-value">{{ licenseInfo.license_type === 'trial' ? '试用版' : '正式版' }}</div>
        </div>
        <div class="license-info-item">
          <div class="license-info-label">设备 ID</div>
          <div class="license-info-value" style="font-size: 12px; word-break: break-all; color: #1890ff;">{{ licenseInfo.machine_id || '-' }}</div>
          <div class="license-info-hint">激活失败时，请将此ID提供给客服</div>
        </div>
      </div>

      <!-- 试用提示 -->
      <div v-if="!licenseInfo.is_activated && licenseInfo.license_type !== 'trial'" class="trial-tip" style="text-align: center; color: #1890ff; margin-bottom: 16px; font-size: 14px;">
        联系我们获取三天试用卡
      </div>

      <!-- 购买二维码 -->
      <div v-if="!licenseInfo.is_activated || licenseInfo.days_remaining <= 7" class="license-qr-section">
        <h4 style="margin-bottom: 16px;">购买授权</h4>
        <img src="../assets/qr.jpg" alt="购买二维码" class="license-qr" />
        <p class="license-info-label" style="margin-top: 8px;">扫描二维码联系客服购买授权码</p>
      </div>

      <!-- 价格信息 -->
      <div v-if="!licenseInfo.is_activated || licenseInfo.days_remaining <= 7" class="license-pricing">
        <div class="pricing-card">
          <div class="pricing-days">30 天</div>
          <div class="pricing-price">¥88</div>
        </div>
        <div class="pricing-card">
          <div class="pricing-days">90 天</div>
          <div class="pricing-price">¥188</div>
        </div>
        <div class="pricing-card">
          <div class="pricing-days">365 天</div>
          <div class="pricing-price">¥388</div>
        </div>
      </div>

      <!-- 联系方式 -->
      <div v-if="!licenseInfo.is_activated || licenseInfo.days_remaining <= 7" class="license-contact">
        <p><strong>客服联系方式</strong></p>
        <p style="margin-top: 8px;">微信: fhai78988</p>
      </div>

      <!-- 激活输入框 -->
      <div class="license-input-section">
        <el-input
          v-model="licenseKey"
          placeholder="请输入授权码"
          size="large"
          :disabled="activating"
        />
        <el-button
          type="primary"
          size="large"
          @click="activateLicense"
          :loading="activating"
        >
          {{ licenseInfo.is_activated ? '续期' : '激活' }}
        </el-button>
      </div>

      <!-- 解绑按钮 -->
      <div v-if="licenseInfo.is_activated" style="text-align: center; margin-top: 24px;">
        <el-button type="danger" plain @click="deactivateLicense" :loading="deactivating">
          解绑当前设备
        </el-button>
        <p class="form-hint" style="margin-top: 8px;">解绑后可在其他设备上使用此授权码</p>
      </div>
    </div>

    <!-- 授权说明 -->
    <el-card>
      <template #header>
        <span>授权说明</span>
      </template>
      <el-timeline>
        <el-timeline-item type="primary">
          <h4>购买授权码</h4>
          <p class="license-info-label">扫描二维码或联系客服购买授权码</p>
        </el-timeline-item>
        <el-timeline-item type="success">
          <h4>输入授权码</h4>
          <p class="license-info-label">在上方输入框中输入您获得的授权码</p>
        </el-timeline-item>
        <el-timeline-item type="warning">
          <h4>点击激活</h4>
          <p class="license-info-label">点击激活按钮完成授权绑定</p>
        </el-timeline-item>
        <el-timeline-item type="info">
          <h4>开始使用</h4>
          <p class="license-info-label">激活成功后即可使用全部功能</p>
        </el-timeline-item>
      </el-timeline>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api, formatDateTime } from '../utils/api.js'

const licenseInfo = ref({
  is_activated: false,
  is_trial: false,
  expire_at: null,
  activated_at: null,
  machine_id: '',
  total_days: 0,
  days_remaining: 0,
  license_type: null,
  is_expired: true
})
const licenseKey = ref('')
const activating = ref(false)
const deactivating = ref(false)

const loadLicenseInfo = async () => {
  try {
    const response = await api('/license/info')
    console.log('[License] API响应:', response)
    console.log('[License] is_expired:', response?.is_expired, 'days_remaining:', response?.days_remaining)
    // /license/info 返回 LicenseInfoResponse 直接序列化，无 data 包装
    licenseInfo.value = response || {
      is_activated: false,
      is_trial: false,
      expire_at: null,
      activated_at: null,
      machine_id: '',
      total_days: 0,
      days_remaining: 0,
      license_type: null,
      is_expired: true
    }
  } catch (error) {
    console.error('加载授权信息失败:', error)
    licenseInfo.value = {
      is_activated: false,
      is_trial: false,
      expire_at: null,
      activated_at: null,
      machine_id: '',
      total_days: 0,
      days_remaining: 0,
      license_type: null,
      is_expired: true
    }
  }
}

const activateLicense = async () => {
  if (!licenseKey.value.trim()) {
    ElMessage.warning('请输入授权码')
    return
  }

  activating.value = true
  console.log('[License] 开始激活，请求参数:', {
    license_key_length: licenseKey.value.trim().length,
    method: 'POST',
    path: '/license/activate'
  })
  try {
    const response = await api('/license/activate', {
      method: 'POST',
      _body: { license_key: licenseKey.value.trim() }
    })
    console.log('[License] 激活响应:', JSON.stringify(response))

    if (response.success) {
      ElMessage.success('授权激活成功！')
      licenseKey.value = ''
      await loadLicenseInfo()
    } else {
      // 构建详细的错误信息
      const parts = []
      if (response.error) parts.push(response.error)
      if (response.error_detail) parts.push(response.error_detail)
      if (response.http_status) parts.push(`HTTP状态码: ${response.http_status}`)
      if (response.server_response) {
        const sr = JSON.stringify(response.server_response)
        if (sr && sr !== '{}') parts.push(`服务器响应: ${sr}`)
      }
      const detailedMsg = parts.join(' | ')
      console.error('[License] 激活失败详细信息:', {
        error: response.error,
        error_detail: response.error_detail,
        http_status: response.http_status,
        server_response: response.server_response,
        machine_id: licenseInfo.value.machine_id
      })
      ElMessage.error(detailedMsg || '激活失败')
    }
  } catch (error) {
    const errorMsg = error.data?.detail || error.message || '激活失败'
    console.error('[License] 激活请求异常:', error)
    ElMessage.error('激活失败: ' + errorMsg)
  } finally {
    activating.value = false
  }
}

const deactivateLicense = async () => {
  try {
    await ElMessageBox.confirm(
      '确定要解绑当前设备吗？解绑后授权码可在其他设备上使用。',
      '确认解绑',
      {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
      }
    )

    deactivating.value = true
    try {
      const response = await api('/license/deactivate', { method: 'POST' })
      if (response.success) {
        ElMessage.success('解绑成功！')
        await loadLicenseInfo()
      } else {
        ElMessage.error(response.message || '解绑失败')
      }
    } catch (error) {
      const errorMsg = error.data?.detail || error.message || '解绑失败'
      ElMessage.error('解绑失败: ' + errorMsg)
    } finally {
      deactivating.value = false
    }
  } catch (error) {
    if (error !== 'cancel') {
      console.error('解绑错误:', error)
    }
  }
}

onMounted(() => {
  loadLicenseInfo()
})
</script>

<style scoped>
.page-title {
  font-size: 20px;
  font-weight: 500;
  margin: 0;
}

.license-container {
  max-width: 800px;
  margin: 0 auto;
}

.license-card {
  background: var(--el-bg-color);
  border-radius: 8px;
  padding: 32px;
  margin-bottom: 24px;
  box-shadow: 0 2px 12px rgba(0,0,0,0.1);
}

.license-title {
  text-align: center;
  font-size: 24px;
  margin-bottom: 8px;
}

.license-subtitle {
  text-align: center;
  color: var(--el-text-color-regular);
  margin-bottom: 24px;
}

.license-status {
  text-align: center;
  padding: 24px;
  border-radius: 8px;
  margin-bottom: 24px;
}

.license-status.activated {
  background: var(--el-color-success-light-9);
  border: 1px solid var(--el-color-success-light-5);
}

.license-status.trial {
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-5);
}

.license-status.expired {
  background: var(--el-color-danger-light-9);
  border: 1px solid var(--el-color-danger-light-5);
}

.license-status-icon {
  margin-bottom: 8px;
}

.license-status-title {
  font-size: 18px;
  font-weight: 500;
  margin-bottom: 4px;
}

.license-status-desc {
  color: var(--el-text-color-regular);
}

.license-qr-section {
  text-align: center;
  margin-bottom: 24px;
}

.license-qr {
  max-width: 200px;
  border-radius: 8px;
}

.license-contact {
  text-align: center;
  margin-bottom: 24px;
  padding: 16px;
  background: var(--el-fill-color-light);
  border-radius: 8px;
}

.license-pricing {
  display: flex;
  justify-content: center;
  gap: 16px;
  margin-bottom: 24px;
}

.pricing-card {
  text-align: center;
  padding: 16px 24px;
  border: 2px solid #e8e8e8;
  border-radius: 8px;
  min-width: 100px;
}

.pricing-card:hover {
  border-color: #1890ff;
}

.pricing-days {
  font-size: 16px;
  font-weight: 500;
  margin-bottom: 4px;
}

.pricing-price {
  font-size: 24px;
  color: #1890ff;
  font-weight: bold;
}

.license-input-section {
  display: flex;
  gap: 12px;
  max-width: 500px;
  margin: 0 auto;
}

.license-info-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
}

.license-info-item {
  padding: 12px;
  background: var(--el-fill-color-light);
  border-radius: 4px;
}

.license-info-label {
  font-size: 12px;
  color: var(--el-text-color-regular);
  margin-bottom: 4px;
}

.license-info-value {
  font-size: 14px;
  font-weight: 500;
}

.license-info-hint {
  font-size: 11px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}

.trial-tip {
  padding: 10px;
  background: var(--el-color-primary-light-9);
  border-radius: 6px;
  border: 1px solid var(--el-color-primary-light-5);
}

.form-hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}
</style>
