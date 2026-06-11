<template>
  <div class="help-page">
    <div class="page-header">
      <div>
        <h2 class="page-title">使用帮助</h2>
        <p class="page-subtitle">帮助您完成基础配置、任务创建和浏览器窗口启动（支持 AdsPower 和 Octo）。</p>
      </div>
      <el-tag type="warning" size="large">自动化功能仍在开发测试中</el-tag>
    </div>

    <!-- 右侧锚点目录 -->
    <nav class="help-toc">
      <div class="toc-title">目录</div>
      <ul class="toc-list">
        <li><a href="#preparation" :class="{ active: activeSection === 'preparation' }">一、开始前准备</a></li>
        <li><a href="#proxy" :class="{ active: activeSection === 'proxy' }">二、代理配置说明</a></li>
        <li><a href="#task-config" :class="{ active: activeSection === 'task-config' }">三、任务配置说明</a></li>
        <li><a href="#window-logic" :class="{ active: activeSection === 'window-logic' }">四、窗口启动逻辑</a></li>
        <li><a href="#workflow" :class="{ active: activeSection === 'workflow' }">五、推荐使用流程</a></li>
        <li><a href="#capabilities" :class="{ active: activeSection === 'capabilities' }">六、当前可做的事情</a></li>
        <li><a href="#beta" :class="{ active: activeSection === 'beta' }">七、开发测试中的功能</a></li>
        <li><a href="#tips" :class="{ active: activeSection === 'tips' }">八、常见提示</a></li>
      </ul>
    </nav>

    <!-- 主内容区域 -->
    <div class="help-content">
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

      <el-card id="preparation" class="help-card">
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

      <el-card id="proxy" class="help-card">
        <template #header>
          <span>二、代理配置说明</span>
        </template>
        <el-tabs>
          <el-tab-pane label="单层代理">
            <p class="proxy-intro">单层代理适用于大部分场景，只需配置一个代理服务器即可。系统会直接将浏览器流量路由到配置的代理。</p>
            <el-steps direction="vertical" :space="60" :active="3" finish-status="success">
              <el-step title="获取代理信息">
                <template #description>
                  <div>从代理服务商处获取代理地址、端口、用户名和密码。</div>
                  <div class="proxy-example">示例：host = <span class="code">us.proxy.com</span>，port = <span class="code">8080</span></div>
                </template>
              </el-step>
              <el-step title="添加代理">
                <template #description>
                  <div>进入「代理管理」，点击「添加代理」。</div>
                  <div>填写名称、类型（HTTP/HTTPS/SOCKS5/SSH）、地址、端口，如有认证则填写用户名和密码。</div>
                </template>
              </el-step>
              <el-step title="绑定到任务">
                <template #description>
                  <div>创建或编辑任务时，从代理下拉框中选择已配置的代理。</div>
                  <div>启动任务后，浏览器窗口将通过该代理访问网络。</div>
                </template>
              </el-step>
            </el-steps>
            <div class="config-note" style="margin-top: 16px;">
              <strong>注意：</strong>如果系统配置中启用了上游代理（第一层），即使使用单层代理模式，流量也会经过双层代理链。
            </div>
          </el-tab-pane>

          <el-tab-pane label="双层代理配置">
            <p class="proxy-intro">本系统内置了代理桥接功能，无需在 Clash 中配置代理链即可实现双层代理。</p>

            <el-alert title="双层代理原理" type="info" :closable="false" show-icon style="margin-bottom: 16px;">
              <p><strong>第一层代理（系统级）：</strong>在「系统配置 → 上游代理设置」中配置，通常是本地的 SOCKS5 代理（如 Clash），用于连接外网。</p>
              <p><strong>第二层代理（任务级）：</strong>在「代理管理」中配置，是您实际要使用的代理（如住宅代理、数据中心代理）。</p>
              <p style="margin-top: 8px;"><strong>流量路径：</strong>浏览器 → 桥接代理(本地HTTP) → 第一层代理(SOCKS5) → 第二层代理 → 目标网站</p>
            </el-alert>

            <el-divider content-position="left">配置步骤</el-divider>

            <div class="proxy-config">
              <h4>第一步：配置第一层代理（上游代理）</h4>
              <ol class="config-steps">
                <li>进入「系统配置 → 上游代理设置」。</li>
                <li>启用上游代理开关。</li>
                <li>填写配置信息：
                  <ul class="config-sub-steps">
                    <li><strong>协议类型：</strong>SOCKS5（目前仅支持）</li>
                    <li><strong>代理地址：</strong><span class="code">127.0.0.1</span>（Clash 等代理工具运行在本机时）</li>
                    <li><strong>代理端口：</strong><span class="code">1080</span>（Clash 默认 SOCKS5 端口）</li>
                    <li><strong>用户名/密码：</strong>根据您的代理工具配置填写（可选）</li>
                  </ul>
                </li>
                <li>点击「测试连接」确认配置正确。</li>
                <li>点击「保存」。</li>
              </ol>
              <div class="config-note">
                <strong>Clash 配置位置：</strong>打开 Clash for Windows → General → 找到「SOCKS Port」（默认 <span class="code">1080</span>）和「HTTP Port」（默认 <span class="code">7890</span>）。上游代理需要使用 SOCKS5 协议，所以请使用 <span class="code">1080</span> 端口。
              </div>

              <h4>第二步：配置第二层代理（任务代理）</h4>
              <ol class="config-steps">
                <li>进入「代理管理」，点击「添加代理」。</li>
                <li>填写您从代理服务商获取的代理信息：
                  <ul class="config-sub-steps">
                    <li><strong>代理名称：</strong>美国住宅代理</li>
                    <li><strong>代理类型：</strong>HTTP/HTTPS/SOCKS5（根据您的代理服务商）</li>
                    <li><strong>主机地址：</strong><span class="code">proxy.provider.com</span></li>
                    <li><strong>端口：</strong><span class="code">8080</span></li>
                    <li><strong>用户名/密码：</strong>代理服务商的认证信息</li>
                  </ul>
                </li>
                <li>点击「添加」。</li>
              </ol>

              <h4>第三步：在任务中使用双层代理</h4>
              <ol class="config-steps">
                <li>创建或编辑任务。</li>
                <li>在「代理配置」下拉框中选择第二步中添加的代理（如「美国住宅代理」）。</li>
                <li>保存任务。</li>
                <li>启动任务。</li>
              </ol>

              <h4>第四步：验证配置</h4>
              <ol class="config-steps">
                <li>在任务详情页启动浏览器窗口。</li>
                <li>打开浏览器后，访问 <a href="https://www.whatismyip.com" target="_blank">whatismyip.com</a> 检查 IP 地址。</li>
                <li>确认显示的 IP 是您第二层代理（住宅代理）的 IP，而不是本地 IP。</li>
              </ol>
            </div>

            <el-divider content-position="left">配置示例</el-divider>

            <div class="proxy-config">
              <p><strong>场景：</strong>您有一台 Clash 代理运行在本地（127.0.0.1:1080），以及一个美国住宅代理需要通过 Clash 访问。</p>
              
              <p><strong>上游代理设置（第一层）：</strong></p>
              <div class="code-block">
                {
                  "enabled": true,
                  "protocol": "socks5",
                  "host": "127.0.0.1",
                  "port": 1080,
                  "username": "",
                  "password": ""
                }
              </div>

              <p style="margin-top: 16px;"><strong>代理管理中添加（第二层）：</strong></p>
              <div class="code-block">
                名称: 美国住宅代理<br/>
                类型: SOCKS5<br/>
                地址: proxy.provider.com<br/>
                端口: 1080<br/>
                用户名: myuser<br/>
                密码: mypassword
              </div>

              <p style="margin-top: 16px;"><strong>最终流量路径：</strong></p>
              <div class="code-block">
                浏览器 → 127.0.0.1:xxxxx(桥接) → 127.0.0.1:1080(Clash) → proxy.provider.com:1080(住宅代理) → 目标网站
              </div>
            </div>

            <el-divider content-position="left">常见问题</el-divider>

            <ul class="help-list">
              <li><strong>上游代理需要认证吗？</strong>如果您的 Clash 等工具配置了认证，需要填写用户名和密码；如果没有配置认证，留空即可。</li>
              <li><strong>第一层代理端口是多少？</strong>Clash 默认 SOCKS5 端口是 <span class="code">1080</span>，HTTP 端口是 <span class="code">7890</span>。本系统上游代理仅支持 SOCKS5 协议，请使用 <span class="code">1080</span> 端口。</li>
              <li><strong>不启用上游代理会怎样？</strong>如果关闭上游代理，系统会直接使用任务中配置的代理（单层代理模式）。</li>
              <li><strong>双层代理速度变慢？</strong>双层代理会增加网络延迟，但可以访问特定地区的代理服务或提高稳定性。</li>
              <li><strong>如何验证双层代理是否生效？</strong>访问 <a href="https://www.whatismyip.com" target="_blank">whatismyip.com</a> 检查 IP，应显示第二层代理的 IP。</li>
            </ul>
          </el-tab-pane>
        </el-tabs>
      </el-card>

      <el-card id="task-config" class="help-card">
        <template #header>
          <span>三、任务配置说明</span>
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

      <el-card id="window-logic" class="help-card">
        <template #header>
          <span>四、窗口启动逻辑</span>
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

      <el-card id="workflow" class="help-card">
        <template #header>
          <span>五、推荐使用流程</span>
        </template>
        <el-steps direction="vertical" :active="5" finish-status="success">
          <el-step title="1. 检查授权" description="先确认软件已经激活。" />
          <el-step title="2. 配置指纹浏览器" description="选择并配置 AdsPower 或 Octo，完成连接测试。" />
          <el-step title="3. 配置代理" description="根据需要配置单层或双层代理，详细说明见上方「代理配置说明」。" />
          <el-step title="4. 新建任务" description="填写问卷链接、Prompt、停止关键词等信息，选择代理。" />
          <el-step title="5. 启动任务" description="输入本次窗口数量，等待浏览器打开对应页面。" />
        </el-steps>
      </el-card>

      <el-card id="capabilities" class="help-card">
        <template #header>
          <span>六、当前可做的事情</span>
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

      <el-card id="beta" class="help-card">
        <template #header>
          <span>七、开发测试中的功能</span>
        </template>
        <ul class="help-list warning-list">
          <li>自动化答题流程仍在开发测试中，结果和稳定性还会继续调整。</li>
          <li>视觉分析、自动停止、人工介入等自动化相关功能请先小规模验证后再正式使用。</li>
          <li>如果自动化未达到预期，建议先使用窗口启动和手动操作流程。</li>
        </ul>
      </el-card>

      <el-card id="tips" class="help-card">
        <template #header>
          <span>八、常见提示</span>
        </template>
        <ul class="help-list">
          <li>连接浏览器失败时，先确认对应客户端（AdsPower 或 Octo）是否已启动，以及 API 地址是否正确。</li>
          <li>任务无法启动时，先检查授权状态、代理是否可用，以及浏览器是否还有可用 Profile（AdsPower 模式）。</li>
          <li>如果更改了浏览器、模型或应用配置，建议保存后再重新操作相关任务。</li>
          <li>切换指纹浏览器后，新的任务会使用新的浏览器，历史任务记录不受影响。</li>
          <li>使用代理时，建议先单独测试代理是否可用，再绑定到任务中使用。</li>
        </ul>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'

const activeSection = ref('preparation')

const tocItems = [
  { id: 'preparation', title: '一、开始前准备' },
  { id: 'proxy', title: '二、代理配置说明' },
  { id: 'task-config', title: '三、任务配置说明' },
  { id: 'window-logic', title: '四、窗口启动逻辑' },
  { id: 'workflow', title: '五、推荐使用流程' },
  { id: 'capabilities', title: '六、当前可做的事情' },
  { id: 'beta', title: '七、开发测试中的功能' },
  { id: 'tips', title: '八、常见提示' }
]

const handleScroll = () => {
  const scrollTop = window.scrollY + 100
  for (const item of tocItems) {
    const element = document.getElementById(item.id)
    if (element) {
      const offsetTop = element.offsetTop
      const offsetBottom = offsetTop + element.offsetHeight
      if (scrollTop >= offsetTop && scrollTop < offsetBottom) {
        activeSection.value = item.id
        break
      }
    }
  }
}

onMounted(() => {
  window.addEventListener('scroll', handleScroll)
})

onUnmounted(() => {
  window.removeEventListener('scroll', handleScroll)
})
</script>

<style scoped>
.help-page {
  padding: 0;
  position: relative;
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

/* 右侧锚点目录 */
.help-toc {
  position: fixed;
  top: 100px;
  right: 40px;
  width: 200px;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 16px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  z-index: 100;
}

.toc-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 12px;
  padding-bottom: 8px;
  border-bottom: 1px solid #ebeef5;
}

.toc-list {
  list-style: none;
  padding: 0;
  margin: 0;
}

.toc-list li {
  margin-bottom: 8px;
}

.toc-list a {
  display: block;
  font-size: 13px;
  color: #606266;
  text-decoration: none;
  padding: 4px 8px;
  border-radius: 4px;
  transition: all 0.3s;
  line-height: 1.4;
}

.toc-list a:hover {
  color: #409eff;
  background: #ecf5ff;
}

.toc-list a.active {
  color: #409eff;
  background: #ecf5ff;
  font-weight: 500;
}

/* 主内容区域 */
.help-content {
  max-width: 900px;
  margin-right: 260px;
}

.help-card {
  margin-bottom: 20px;
}

/* 滚动条美化 */
.help-content::-webkit-scrollbar {
  width: 6px;
}

.help-content::-webkit-scrollbar-thumb {
  background: #dcdfe6;
  border-radius: 3px;
}

.help-content::-webkit-scrollbar-track {
  background: #f5f7fa;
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

/* 代理配置相关样式 */
.proxy-intro {
  color: #666;
  margin-bottom: 16px;
  line-height: 1.6;
}

.proxy-example {
  margin-top: 8px;
  font-size: 13px;
  color: #909399;
}

.code {
  background: #f5f5f5;
  padding: 2px 6px;
  border-radius: 3px;
  font-family: Consolas, Monaco, 'Courier New', monospace;
  color: #d63223;
}

:deep(.el-divider--horizontal) {
  margin: 16px 0;
}

.proxy-config h4 {
  color: #303133;
  margin: 16px 0 8px 0;
  font-size: 14px;
}

.config-steps {
  padding-left: 20px;
  color: #606266;
  line-height: 1.8;
}

.config-steps li {
  margin-bottom: 8px;
}

.config-sub-steps {
  margin-top: 8px;
  padding-left: 20px;
  list-style-type: disc;
}

.config-sub-steps li {
  margin-bottom: 4px;
}

.config-note {
  margin-top: 12px;
  padding: 10px;
  background: #fdf6ec;
  border-radius: 4px;
  font-size: 13px;
  color: #e6a23c;
}

.code-block {
  margin-top: 8px;
  padding: 12px;
  background: #282c34;
  border-radius: 4px;
  font-family: Consolas, Monaco, 'Courier New', monospace;
  font-size: 12px;
  color: #abb2bf;
  white-space: pre-wrap;
  word-break: break-all;
}

/* 响应式布局 */
@media (max-width: 1200px) {
  .help-toc {
    display: none;
  }
  
  .help-content {
    margin-right: 0;
    max-width: 100%;
  }
}

@media (max-width: 992px) {
  .page-header {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
