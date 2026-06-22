<template>
  <el-dialog
    v-model="visible"
    title="人工介入"
    width="680px"
    :close-on-click-modal="false"
    :close-on-press-escape="false"
    draggable
  >
    <!-- 状态信息 -->
    <div class="intervention-info">
      <el-alert
        :title="currentIntervention?.reason || '需要人工处理'"
        type="warning"
        :closable="false"
        show-icon
      />
      <div class="info-grid">
        <div class="info-item">
          <span class="label">任务 ID：</span>
          <span>{{ currentIntervention?.task_id }}</span>
        </div>
        <div class="info-item">
          <span class="label">窗口：</span>
          <span>{{ currentIntervention?.slot_id }}</span>
        </div>
        <div class="info-item">
          <span class="label">等待时长：</span>
          <span>{{ elapsedTime }}</span>
        </div>
      </div>
    </div>

    <!-- 截图预览 -->
    <div v-if="currentIntervention?.screenshot_b64" class="screenshot-preview">
      <p class="section-label">当前页面截图</p>
      <el-image
        :src="`data:image/jpeg;base64,${currentIntervention.screenshot_b64}`"
        fit="contain"
        :preview-src-list="[`data:image/jpeg;base64,${currentIntervention.screenshot_b64}`]"
        class="screenshot-image"
      />
    </div>

    <!-- 处理说明 -->
    <div class="action-guide">
      <p class="section-label">请在浏览器窗口中完成以下操作：</p>
      <ul>
        <li v-for="(step, i) in actionSteps" :key="i">{{ step }}</li>
      </ul>
    </div>

    <template #footer>
      <div class="dialog-footer">
        <span class="timeout-hint">剩余 {{ remainingTime }} 自动终止</span>
        <el-button @click="handleSkip">跳过此页</el-button>
        <el-button type="danger" @click="handleAbort">中止任务</el-button>
        <el-button type="primary" @click="handleResume">已完成，继续自动化</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch, onUnmounted } from 'vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  intervention: {
    type: Object,
    default: null
  }
})

const emit = defineEmits(['update:modelValue', 'resume', 'skip', 'abort'])

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const currentIntervention = computed(() => props.intervention)

// 计时
const startTime = ref(null)
const elapsed = ref(0)
let timer = null

const actionSteps = computed(() => {
  const reason = currentIntervention.value?.reason || ''
  if (reason.includes('滑块') || reason.includes('slider')) {
    return ['1. 完成页面上的滑块验证', '2. 等待验证通过', '3. 点击「已完成，继续自动化」']
  }
  if (reason.includes('验证码') || reason.includes('captcha')) {
    return ['1. 完成人机验证', '2. 等待验证通过', '3. 点击「已完成，继续自动化」']
  }
  if (reason.includes('人机')) {
    return ['1. 完成人机验证或选择题', '2. 如有必要，手动填写答案', '3. 点击「已完成，继续自动化」']
  }
  return ['1. 手动处理当前页面', '2. 如有必要，手动填写答案', '3. 点击「已完成，继续自动化」']
})

const elapsedTime = computed(() => {
  const s = elapsed.value
  const m = Math.floor(s / 60)
  const sec = s % 60
  return m > 0 ? `${m}分${sec}秒` : `${sec}秒`
})

const TOTAL_SECONDS = 600 // 10分钟
const remainingSeconds = computed(() => Math.max(0, TOTAL_SECONDS - elapsed.value))
const remainingTime = computed(() => {
  const s = remainingSeconds.value
  const m = Math.floor(s / 60)
  const sec = s % 60
  return m > 0 ? `${m}分${sec}秒` : `${sec}秒`
})

watch(visible, (val) => {
  if (val) {
    startTime.value = Date.now()
    elapsed.value = 0
    timer = setInterval(() => {
      elapsed.value = Math.floor((Date.now() - startTime.value) / 1000)
    }, 1000)
  } else {
    clearInterval(timer)
    timer = null
  }
})

onUnmounted(() => {
  clearInterval(timer)
})

const handleResume = () => {
  emit('resume', currentIntervention.value)
  visible.value = false
}

const handleSkip = () => {
  emit('skip', currentIntervention.value)
  visible.value = false
}

const handleAbort = () => {
  emit('abort', currentIntervention.value)
  visible.value = false
}
</script>

<style scoped>
.intervention-info {
  margin-bottom: 16px;
}

.info-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-top: 12px;
}

.info-item {
  font-size: 13px;
}

.info-item .label {
  color: var(--el-text-color-secondary);
}

.section-label {
  font-size: 13px;
  color: var(--el-text-color-regular);
  margin-bottom: 8px;
  font-weight: 500;
}

.screenshot-preview {
  margin-bottom: 16px;
}

.screenshot-image {
  border: 1px solid var(--el-border-color-light);
  border-radius: 4px;
  max-height: 300px;
  width: 100%;
  background: var(--el-fill-color-light);
}

.action-guide {
  background: var(--el-color-success-light-9);
  border: 1px solid var(--el-color-success-light-5);
  border-radius: 4px;
  padding: 12px 16px;
}

.action-guide ul {
  margin: 0;
  padding-left: 20px;
}

.action-guide li {
  font-size: 13px;
  color: var(--el-text-color-regular);
  line-height: 1.8;
}

.dialog-footer {
  display: flex;
  align-items: center;
  gap: 8px;
}

.timeout-hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-right: auto;
}
</style>
