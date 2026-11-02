<template>
  <el-dialog
    v-model="visible"
    :title="`自动化配置 - ${taskName}`"
    width="620px"
    :close-on-click-modal="false"
    destroy-on-close
  >
    <div v-if="loading" class="loading-overlay">
      <el-spinner />
    </div>
    <el-collapse v-model="activeGroups" :disabled="loading">
      <!-- 基础设置 -->
      <el-collapse-item title="基础设置" name="basic">
        <el-form label-width="160px" class="config-form">
          <el-form-item label="启用自动化执行">
            <el-switch v-model="form.enable_automation" />
          </el-form-item>
          <el-form-item label="启用视觉缓存">
            <el-switch v-model="form.enable_vision_cache" />
            <div class="form-hint">相同页面复用 VLM 结果，节省 API 调用</div>
          </el-form-item>
          <el-form-item label="最大重试次数">
            <el-input-number v-model="form.max_retries" :min="1" :max="10" />
            <span class="unit-label">次</span>
          </el-form-item>
        </el-form>
      </el-collapse-item>

      <!-- 任务 Prompt -->
      <el-collapse-item title="任务 Prompt" name="prompt">
        <el-form label-width="160px" class="config-form">
          <el-form-item label="任务 Prompt">
            <el-input
              v-model="form.task_prompt"
              type="textarea"
              :rows="5"
              placeholder="画像要求/答题策略，例如：30岁左右，中等收入群体，不要选择其他选项"
            />
            <div class="form-hint">描述被访用户画像和答题约束，作为 LLM 生成答案的上下文</div>
          </el-form-item>
        </el-form>
      </el-collapse-item>

      <!-- 画像 Prompt -->
      <el-collapse-item title="画像 Prompt" name="persona_prompt">
        <el-form label-width="160px" class="config-form">
          <el-form-item label="画像 Prompt">
            <el-input
              v-model="form.persona_prompt"
              type="textarea"
              :rows="5"
              placeholder="约束窗口画像的生成范围和规则，例如：男性，25-35岁，本科及以上学历，IT/互联网行业"
            />
            <div class="form-hint">定义生成用户画像时的约束条件，包括年龄、性别、职业等范围限定</div>
          </el-form-item>
        </el-form>
      </el-collapse-item>

      <!-- 控制关键词 -->
      <el-collapse-item title="控制关键词" name="control_keywords">
        <el-form label-width="160px" class="config-form">
          <el-form-item label="自停关键词">
            <el-input
              v-model="form.auto_stop_keywords"
              type="textarea"
              :rows="5"
              placeholder="每行一个关键词，命中后自动停止自动化答题&#10;例如：&#10;感谢&#10;完成&#10;已提交"
            />
            <div class="form-hint">每行一个关键词，检测到任意一个即自动停止自动化答题</div>
          </el-form-item>
          <el-form-item label="重启关键词">
            <el-input
              v-model="form.auto_restart_keywords"
              type="textarea"
              :rows="5"
              placeholder="每行一个关键词，命中后关闭窗口并重新打开&#10;例如：&#10;超时&#10;错误&#10;崩溃"
            />
            <div class="form-hint">
              自动检测窗口内所有标签页（AdsPower 启动页除外），页面加载完成后命中任意关键词，立即关闭该窗口并用原环境重新打开
            </div>
          </el-form-item>
          <el-form-item label="单窗口重启上限">
            <el-input-number v-model="form.max_restart_count" :min="1" :max="20" />
            <div class="form-hint">同一窗口命中关键词最多重启多少次，超过后停止自动重启并记录错误信息</div>
          </el-form-item>
        </el-form>
      </el-collapse-item>

      <!-- 执行参数 -->
      <el-collapse-item title="执行参数" name="execution">
        <el-form label-width="160px" class="config-form">
          <el-form-item label="启用自动化点击">
            <el-switch v-model="form.enable_click_execution" />
            <div class="form-hint">关闭后仅截图识别，不执行点击和页面推进，方便调试标注</div>
          </el-form-item>
          <el-form-item label="随机延迟范围">
            <el-input-number v-model="form.random_delay_min" :min="100" :max="5000" :step="100" />
            <span class="range-separator">~</span>
            <el-input-number v-model="form.random_delay_max" :min="500" :max="10000" :step="100" />
            <span class="unit-label">毫秒</span>
          </el-form-item>
          <el-form-item label="点击重试次数">
            <el-input-number v-model="form.click_retry_times" :min="1" :max="10" />
            <span class="unit-label">次</span>
          </el-form-item>
          <el-form-item label="页面加载超时">
            <el-input-number v-model="form.page_load_timeout" :min="5000" :max="120000" :step="1000" />
            <span class="unit-label">毫秒</span>
          </el-form-item>
          <el-form-item label="推进按钮超时">
            <el-input-number v-model="form.next_button_timeout" :min="5000" :max="60000" :step="1000" />
            <span class="unit-label">毫秒</span>
          </el-form-item>
        </el-form>
      </el-collapse-item>

      <!-- 截图设置 -->
      <el-collapse-item title="截图设置" name="screenshot">
        <el-form label-width="160px" class="config-form">
          <el-form-item label="保留原始截图">
            <el-switch v-model="form.save_original_screenshot" />
            <div class="form-hint">保存原始截图和坐标标注后的截图，用于开发调试</div>
          </el-form-item>
          <el-form-item label="图片压缩质量">
            <el-input-number v-model="form.screenshot_quality" :min="10" :max="100" />
            <span class="unit-label">(1-100，越低越小但画质越差)</span>
          </el-form-item>
        </el-form>
      </el-collapse-item>

      <!-- 页面检测 -->
      <el-collapse-item title="页面检测" name="detection">
        <el-form label-width="160px" class="config-form">
          <el-form-item label="页面稳定等待">
            <el-input-number v-model="form.page_stable_max_wait" :min="5" :max="60" />
            <span class="unit-label">秒</span>
          </el-form-item>
          <el-form-item label="DOM稳定持续时间">
            <el-input-number v-model="form.page_stable_duration" :min="1" :max="5" />
            <span class="unit-label">秒</span>
          </el-form-item>
          <el-form-item label="验证码检测阈值">
            <el-input-number v-model="form.captcha_threshold" :min="1" :max="10" :precision="1" :step="0.5" />
            <span class="unit-label">(置信度 >= 此值触发人工介入)</span>
          </el-form-item>
        </el-form>
      </el-collapse-item>

      <!-- 高级设置 -->
      <el-collapse-item title="高级设置" name="advanced">
        <el-form label-width="160px" class="config-form">
          <el-form-item label="元素稳定等待">
            <el-input-number v-model="form.element_stable_duration" :min="200" :max="5000" :step="100" />
            <span class="unit-label">毫秒</span>
          </el-form-item>
        </el-form>
      </el-collapse-item>
    </el-collapse>

    <template #footer>
      <el-button @click="handleReset" :loading="resetting">重置为默认</el-button>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" @click="handleSave" :loading="saving">保存</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, watch, nextTick, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getAutomationConfig,
  updateAutomationConfig,
  resetAutomationConfig,
} from '../utils/api.js'

const props = defineProps({
  modelValue: Boolean,
  taskId: Number,
  taskName: String,
})

const emit = defineEmits(['update:modelValue', 'saved'])

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val),
})

const activeGroups = ref(['basic'])
const saving = ref(false)
const resetting = ref(false)
const loading = ref(false)

const defaultForm = () => ({
  enable_automation: true,
  enable_vision_cache: true,
  max_retries: 3,
  random_delay_min: 500,
  random_delay_max: 2000,
  click_retry_times: 3,
  page_load_timeout: 30000,
  next_button_timeout: 15000,
  element_stable_duration: 1000,
  page_stable_max_wait: 15,
  page_stable_duration: 1,
  captcha_threshold: 3.0,
  save_original_screenshot: false,
  enable_click_execution: true,
  screenshot_quality: 70,
  auto_restart_keywords: '',
  max_restart_count: 5,
  task_prompt: '',
  persona_prompt: '',
  auto_stop_keywords: '',
})

const form = ref(defaultForm())

// 将数据库整数 0/1 转为布尔值
function dbToBool(v) {
  if (v === undefined || v === null) return false
  return v === 1 || v === true || v === '1'
}

// 将布尔值转为数据库整数 0/1
function boolToDb(v) {
  return v ? 1 : 0
}

function normalizeConfig(raw) {
  const data = raw || {}
  return {
    enable_automation: dbToBool(data.enable_automation),
    enable_vision_cache: dbToBool(data.enable_vision_cache),
    max_retries: data.max_retries ?? 3,
    random_delay_min: data.random_delay_min ?? 500,
    random_delay_max: data.random_delay_max ?? 2000,
    click_retry_times: data.click_retry_times ?? 3,
    page_load_timeout: data.page_load_timeout ?? 30000,
    next_button_timeout: data.next_button_timeout ?? 15000,
    element_stable_duration: data.element_stable_duration ?? 1000,
    page_stable_max_wait: data.page_stable_max_wait ?? 15,
    page_stable_duration: data.page_stable_duration ?? 1,
    captcha_threshold: data.captcha_threshold ?? 3.0,
    save_original_screenshot: dbToBool(data.save_original_screenshot),
    enable_click_execution: dbToBool(data.enable_click_execution),
    screenshot_quality: data.screenshot_quality ?? 70,
    auto_restart_keywords: data.auto_restart_keywords ?? '',
    max_restart_count: data.max_restart_count ?? 5,
    task_prompt: data.task_prompt ?? '',
    persona_prompt: data.persona_prompt ?? '',
    auto_stop_keywords: data.auto_stop_keywords ?? '',
  }
}

async function loadConfig() {
  if (!props.taskId) return
  loading.value = true
  try {
    const res = await getAutomationConfig(props.taskId)
    form.value = normalizeConfig(res.data)
  } catch (error) {
    ElMessage.error('加载配置失败: ' + (error.message || '未知错误'))
    form.value = defaultForm()
  } finally {
    loading.value = false
  }
}

watch(() => props.modelValue, (val) => {
  if (val && props.taskId) {
    nextTick(() => {
      loadConfig()
    })
  }
})

async function handleSave() {
  if (!props.taskId) return
  saving.value = true
  try {
    const payload = {
      enable_automation: boolToDb(form.value.enable_automation),
      enable_vision_cache: boolToDb(form.value.enable_vision_cache),
      max_retries: form.value.max_retries,
      random_delay_min: form.value.random_delay_min,
      random_delay_max: form.value.random_delay_max,
      click_retry_times: form.value.click_retry_times,
      page_load_timeout: form.value.page_load_timeout,
      next_button_timeout: form.value.next_button_timeout,
      element_stable_duration: form.value.element_stable_duration,
      page_stable_max_wait: form.value.page_stable_max_wait,
      page_stable_duration: form.value.page_stable_duration,
      captcha_threshold: form.value.captcha_threshold,
      save_original_screenshot: boolToDb(form.value.save_original_screenshot),
      enable_click_execution: boolToDb(form.value.enable_click_execution),
      screenshot_quality: form.value.screenshot_quality,
      auto_restart_keywords: form.value.auto_restart_keywords,
      max_restart_count: form.value.max_restart_count,
      task_prompt: form.value.task_prompt,
      persona_prompt: form.value.persona_prompt,
      auto_stop_keywords: form.value.auto_stop_keywords,
    }
    await updateAutomationConfig(props.taskId, payload)
    ElMessage.success('配置已保存')
    emit('saved')
    visible.value = false
  } catch (error) {
    ElMessage.error('保存失败: ' + (error.message || '未知错误'))
  } finally {
    saving.value = false
  }
}

async function handleReset() {
  if (!props.taskId) return
  try {
    await ElMessageBox.confirm('确定要重置为默认配置吗？当前配置将丢失。', '确认重置', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  resetting.value = true
  try {
    const res = await resetAutomationConfig(props.taskId)
    form.value = normalizeConfig(res.data)
    ElMessage.success('已重置为默认配置')
    emit('saved')
  } catch (error) {
    ElMessage.error('重置失败: ' + (error.message || '未知错误'))
  } finally {
    resetting.value = false
  }
}
</script>

<style scoped>
.loading-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(255, 255, 255, 0.85);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10;
}

.config-form {
  padding-right: 12px;
}

.form-hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
  line-height: 1.4;
}

.unit-label {
  margin-left: 8px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}

.range-separator {
  margin: 0 8px;
  font-size: 13px;
  color: var(--el-text-color-regular);
}

:deep(.el-collapse-item__header) {
  font-weight: 600;
  font-size: 14px;
}
</style>