<template>
  <div class="help-page">
    <div class="page-header">
      <div>
        <h2 class="page-title">使用帮助</h2>
        <p class="page-subtitle">帮助您完成基础配置、任务创建和浏览器窗口启动（支持 AdsPower 和 Octo）。</p>
      </div>
      <el-tag type="warning" size="large">自动化功能仍在开发测试中</el-tag>
    </div>

    <el-alert
      title="当前版本说明"
      type="warning"
      :closable="false"
      show-icon
      style="margin-bottom: 20px;"
    >
      <p>自动化答题、视觉分析、人工介入联动等能力仍在持续开发和测试中。</p>
      <p>如需稳定使用，建议优先把本软件当作任务管理和浏览器窗口启动工具来使用。</p>
    </el-alert>

    <el-alert
      title="全局单浏览器模式"
      type="info"
      :closable="false"
      show-icon
      style="margin-bottom: 20px;"
    >
      <p>系统一次只启用一种指纹浏览器（AdsPower 或 Octo），任务统一继承「系统配置」中的全局设置。</p>
      <p>如需更换浏览器，请到「系统配置 → 指纹浏览器设置 → 重新选择浏览器」。切换仅影响新任务，历史记录不受影响。</p>
      <p>Octo 目前仅支持一次性窗口模式，不保留历史记录，不占用 Profile 数量。</p>
    </el-alert>

    <el-row :gutter="20">
      <el-col :xs="24" :lg="14">
        <el-card class="help-card">
          <template #header>
            <span>一、开始前准备</span>
          </template>
          <el-steps direction="vertical" :active="4" finish-status="success">
            <el-step title="选择指纹浏览器" description="进入「系统配置 → 指纹浏览器设置 → 重新选择浏览器」，选择并配置 AdsPower 或 Octo（一次性）。Octo 需要先安装 Octo 桌面客户端并登录。" />
            <el-step title="测试连接" description="配置完成后点击「测试连接」，确认所选浏览器可用后再进行后续操作。" />
            <el-step title="按需配置代理" description="如果问卷需要特定网络环境，可先到「代理管理」中添加并启用代理。全局单浏览器模式下，代理由系统代理管理统一提供，不再区分平台。" />
            <el-step title="确认授权状态" description="创建任务和启动任务需要有效授权，可在「授权管理」中查看当前状态。" />
          </el-steps>
        </el-card>

        <el-card class="help-card">
          <template #header>
            <span>二、任务配置说明</span>
          </template>
          <el-descriptions :column="1" border>
            <el-descriptions-item label="任务名称">用于区分不同问卷任务，建议按项目名或客户名命名。</el-descriptions-item>
            <el-descriptions-item label="问卷链接">启动窗口后会自动打开这里填写的问卷地址。</el-descriptions-item>
            <el-descriptions-item label="代理配置">可选择「代理管理」里已保存的代理；不选则按当前默认网络环境启动。</el-descriptions-item>
            <el-descriptions-item label="OS 类型">用于指定窗口模拟的操作系统类型，会影响浏览器指纹与 User-Agent。</el-descriptions-item>
            <el-descriptions-item label="任务 Prompt">用于描述目标用户画像、作答限制或倾向，作为后续自动化答题的上下文参考。</el-descriptions-item>
            <el-descriptions-item label="自动停止关键词">支持用「|」分隔多个关键词，例如「感谢|完成|已提交」。自动化检测到匹配内容时会停止。</el-descriptions-item>
            <el-descriptions-item label="启用自动化">关闭后，任务仍可用于窗口管理和手动访问问卷，但不会执行自动化答题。</el-descriptions-item>
            <el-descriptions-item label="启动数量">启动任务时可指定本次打开几个独立窗口，当前界面支持 1 到 20 个。</el-descriptions-item>
          </el-descriptions>
        </el-card>

        <el-card class="help-card">
          <template #header>
            <span>三、窗口启动逻辑</span>
          </template>
          <el-timeline>
            <el-timeline-item type="primary">
              <h4>优先复用已有资源</h4>
              <p>启动任务时，系统会优先检查当前任务已有但未运行的窗口记录，并尝试直接复用。</p>
            </el-timeline-item>
            <el-timeline-item type="success">
              <h4>可复用现有 Profile（AdsPower 模式）</h4>
              <p>如果当前任务可复用的记录不够，系统会继续尝试复用浏览器中尚未被该任务占用的现有 Profile。</p>
            </el-timeline-item>
            <el-timeline-item type="warning">
              <h4>不足时再新建（AdsPower 模式）</h4>
              <p>只有在可复用的窗口和 Profile 都不足时，系统才会新建新的 Profile 并启动。Octo 模式每次启动全新临时会话，无需新建 Profile。</p>
            </el-timeline-item>
            <el-timeline-item type="info">
              <h4>启动前自动同步配置</h4>
              <p>每次启动前，系统会将任务配置的代理、国家/地区和 OS 指纹同步到浏览器，再调用相应 API 启动。</p>
            </el-timeline-item>
            <el-timeline-item type="danger">
              <h4>打开问卷页面</h4>
              <p>窗口启动成功后，系统会尝试在该浏览器中直接打开任务里填写的问卷链接。</p>
            </el-timeline-item>
          </el-timeline>
        </el-card>
      </el-col>

      <el-col :xs="24" :lg="10">
        <el-card class="help-card">
          <template #header>
            <span>四、推荐使用流程</span>
          </template>
          <el-steps direction="vertical" :active="5" finish-status="success">
            <el-step title="1. 检查授权" description="先确认软件已经激活。" />
            <el-step title="2. 配置指纹浏览器" description="选择并配置 AdsPower 或 Octo，完成连接测试。" />
            <el-step title="3. 添加代理" description="如有需要，先把代理配置好并启用。" />
            <el-step title="4. 新建任务" description="填写问卷链接、Prompt、停止关键词等信息。" />
            <el-step title="5. 启动任务" description="输入本次窗口数量，等待浏览器打开对应页面。" />
          </el-steps>
        </el-card>

        <el-card class="help-card">
          <template #header>
            <span>五、当前可做的事情</span>
          </template>
          <ul class="help-list">
            <li>创建、查看、修改、删除任务。</li>
            <li>为任务绑定代理、OS 类型、Prompt 和停止关键词。</li>
            <li>启动指定数量的浏览器窗口并打开问卷页面。</li>
            <li>查看每个任务下的窗口状态、启动时间和关闭时间。</li>
            <li>关闭单个窗口、关闭全部窗口、删除窗口记录。</li>
            <li>管理系统配置、授权信息和代理列表。</li>
          </ul>
        </el-card>

        <el-card class="help-card">
          <template #header>
            <span>六，开发测试中的功能</span>
          </template>
          <ul class="help-list warning-list">
            <li>自动化答题流程仍在开发测试中，结果和稳定性还会继续调整。</li>
            <li>视觉分析、自动停止、人工介入等自动化相关功能请先小规模验证后再正式使用。</li>
            <li>如果自动化未达到预期，建议先使用窗口启动和手动操作流程。</li>
          </ul>
        </el-card>

        <el-card class="help-card">
          <template #header>
            <span>七、常见提示</span>
          </template>
          <ul class="help-list">
            <li>连接浏览器失败时，先确认对应客户端（AdsPower 或 Octo）是否已启动，以及 API 地址是否正确。</li>
            <li>任务无法启动时，先检查授权状态、代理是否可用，以及浏览器是否还有可用 Profile（AdsPower 模式）。</li>
            <li>如果更改了浏览器、模型或应用配置，建议保存后再重新操作相关任务。</li>
            <li>切换指纹浏览器后，新的任务会使用新的浏览器，历史任务记录不受影响。</li>
          </ul>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
</script>

<style scoped>
.help-page {
  padding: 0;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 20px;
}

.page-title {
  font-size: 24px;
  font-weight: 600;
  color: #1f1f1f;
  margin-bottom: 8px;
}

.page-subtitle {
  color: #666;
  line-height: 1.6;
}

.help-card {
  margin-bottom: 20px;
}

.help-list {
  margin: 0;
  padding-left: 20px;
  color: #444;
}

.help-list li {
  line-height: 1.8;
  margin-bottom: 6px;
}

.warning-list li {
  color: #ad6800;
}

@media (max-width: 992px) {
  .page-header {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
