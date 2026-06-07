<template>
  <div>
    <div class="page-header">
      <h2 class="page-title">代理管理</h2>
      <el-button type="primary" @click="handleAdd">
        <el-icon><Plus /></el-icon>添加代理
      </el-button>
    </div>

    <el-card>
      <el-table :data="proxies" v-loading="loading" stripe>
        <el-table-column prop="name" label="代理名称" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">{{ row.name || '-' }}</template>
        </el-table-column>
        <el-table-column prop="protocol" label="代理类型" width="100">
          <template #default="{ row }">{{ row.protocol || '-' }}</template>
        </el-table-column>
        <el-table-column prop="host" label="主机地址" min-width="150">
          <template #default="{ row }">{{ row.host || '-' }}</template>
        </el-table-column>
        <el-table-column prop="port" label="端口" width="80">
          <template #default="{ row }">{{ row.port || '-' }}</template>
        </el-table-column>
        <el-table-column prop="username" label="用户名" width="120">
          <template #default="{ row }">{{ row.username || '-' }}</template>
        </el-table-column>
        <el-table-column prop="remark" label="备注" min-width="150">
          <template #default="{ row }">{{ row.remark || '-' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="handleEdit(row)">编辑</el-button>
            <el-button size="small" type="danger" @click="handleDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-empty v-if="!loading && proxies.length === 0" description="暂无代理配置" />
    </el-card>

    <el-dialog v-model="showDialog" :title="isEdit ? '编辑代理' : '添加代理'" width="500px">
      <el-form :model="form" :rules="formRules" ref="formRef" label-width="100px">
        <el-form-item label="代理名称" prop="name">
          <el-input v-model="form.name" placeholder="给代理起个名字，方便选择" />
          <div class="form-hint">例如：美国住宅代理、英国代理等</div>
        </el-form-item>
        <el-form-item label="代理类型" prop="protocol">
          <el-select v-model="form.protocol" placeholder="请选择代理类型" style="width: 100%">
            <el-option label="HTTP" value="http" />
            <el-option label="HTTPS" value="https" />
            <el-option label="SOCKS5" value="socks5" />
            <el-option label="SSH" value="ssh" />
          </el-select>
        </el-form-item>
        <el-form-item label="主机地址" prop="host">
          <el-input v-model="form.host" placeholder="例: 192.168.0.1 或 us.cliproxy.io" />
        </el-form-item>
        <el-form-item label="端口" prop="port">
          <el-input v-model="form.port" placeholder="例: 8080" />
        </el-form-item>
        <el-form-item label="用户名" prop="user">
          <el-input v-model="form.user" placeholder="代理认证用户名（可选）" />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input v-model="form.password" type="password" placeholder="代理认证密码（可选）" show-password />
        </el-form-item>
        <el-form-item label="备注" prop="remark">
          <el-input v-model="form.remark" placeholder="代理备注信息（可选）" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDialog = false">取消</el-button>
        <el-button type="primary" @click="submitForm" :loading="submitting">{{ isEdit ? '保存' : '添加' }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../utils/api.js'

const proxies = ref([])
const loading = ref(false)
const submitting = ref(false)
const showDialog = ref(false)
const isEdit = ref(false)
const formRef = ref(null)

const form = ref({
  id: null,
  name: '',
  protocol: 'http',
  host: '',
  port: '',
  user: '',
  password: '',
  remark: ''
})

const formRules = {
  name: [{ required: true, message: '请输入代理名称', trigger: 'blur' }],
  protocol: [{ required: true, message: '请选择代理类型', trigger: 'change' }],
  host: [{ required: true, message: '请输入主机地址', trigger: 'blur' }],
  port: [
    { required: true, message: '请输入端口', trigger: 'blur' },
    { pattern: /^\d+$/, message: '端口必须为数字', trigger: 'blur' }
  ]
}

const resetForm = () => {
  form.value = {
    id: null,
    name: '',
    protocol: 'http',
    host: '',
    port: '',
    user: '',
    password: '',
    remark: ''
  }
}

const loadProxies = async () => {
  loading.value = true
  try {
    const response = await api('/proxies/list', { method: 'GET' })
    const list = response.data?.list ?? response.data ?? null
    proxies.value = Array.isArray(list) ? list : []
  } catch (error) {
    ElMessage.error('加载代理列表失败: ' + error.message)
    proxies.value = []
  } finally {
    loading.value = false
  }
}

const handleAdd = () => {
  isEdit.value = false
  resetForm()
  showDialog.value = true
}

const handleEdit = (row) => {
  isEdit.value = true
  form.value = {
    id: row.id || null,
    name: row.name || '',
    protocol: row.protocol || 'http',
    host: row.host || '',
    port: String(row.port || ''),
    user: row.username || '',
    password: '',
    remark: row.remark || ''
  }
  showDialog.value = true
}

const submitForm = async () => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    const data = {
      name: form.value.name,
      protocol: form.value.protocol,
      host: form.value.host,
      port: form.value.port,
      user: form.value.user || undefined,
      password: form.value.password || undefined,
      remark: form.value.remark || undefined
    }

    if (isEdit.value && form.value.id) {
      await api('/proxies/update', {
        method: 'POST',
        body: JSON.stringify({ proxy_id: form.value.id, ...data })
      })
      ElMessage.success('代理更新成功')
    } else {
      await api('/proxies/create', { method: 'POST', body: JSON.stringify(data) })
      ElMessage.success('代理添加成功')
    }

    showDialog.value = false
    loadProxies()
  } catch (error) {
    ElMessage.error((isEdit.value ? '更新' : '添加') + '代理失败: ' + error.message)
  } finally {
    submitting.value = false
  }
}

const handleDelete = async (row) => {
  if (!row.id) {
    ElMessage.error('代理ID无效')
    return
  }
  try {
    await ElMessageBox.confirm('确定要删除此代理吗？', '确认删除', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    await api('/proxies/delete', {
      method: 'POST',
      body: JSON.stringify({ proxy_ids: [row.id] })
    })
    ElMessage.success('代理删除成功')
    loadProxies()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除代理失败: ' + error.message)
    }
  }
}

onMounted(() => {
  loadProxies()
})
</script>

<style scoped>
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

.form-hint {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}
</style>
