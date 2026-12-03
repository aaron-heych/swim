<template>
  <el-card>
    <template #header>
      <div class="card-head">
        <span>{{ isAdmin ? '全部账号管理' : '教练账号管理' }}</span>
        <el-button type="primary" :icon="Plus" @click="open()">新增{{ isAdmin ? '账号' : '教练' }}</el-button>
      </div>
    </template>
    <el-table :data="list" v-loading="loading">
      <el-table-column prop="name" label="姓名" width="120" />
      <el-table-column prop="username" label="用户名" width="150" />
      <el-table-column label="角色" width="130">
        <template #default="{ row }">
          <el-tag :type="roleTag(row.role)">{{ roleLabel(row.role) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column v-if="isAdmin" label="负责人" width="120">
        <template #default="{ row }">{{ row.manager_name || '-' }}</template>
      </el-table-column>
      <el-table-column prop="phone" label="电话" width="140" />
      <el-table-column prop="venue" label="场馆" min-width="140" />
      <el-table-column label="创建时间" width="170">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="操作" width="170" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" @click="open(row)">编辑</el-button>
          <el-button link type="danger" :disabled="!canDelete(row)" @click="remove(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-card>

  <el-dialog v-model="dialog" :title="form.id ? '编辑账号' : (isAdmin ? '新增账号' : '新增教练')" width="460px">
    <el-form :model="form" label-width="90px">
      <el-form-item label="姓名" required><el-input v-model="form.name" /></el-form-item>
      <el-form-item label="用户名">
        <el-input v-model="form.username" :disabled="!!form.id && !isAdmin" :placeholder="form.id ? '' : '留空自动生成'" />
      </el-form-item>
      <el-form-item :label="form.id ? '重置密码' : '密码'">
        <el-input v-model="form.password" type="password" show-password
                  :placeholder="form.id ? '留空则不修改' : '留空自动生成（至少 6 位）'" />
      </el-form-item>
      <el-form-item v-if="isAdmin" label="角色">
        <el-select v-model="form.role" style="width:100%">
          <el-option label="教练" value="COACH" />
          <el-option label="教练负责人" value="HEAD_COACH" />
          <el-option label="系统管理员" value="SYSTEM_ADMIN" />
        </el-select>
      </el-form-item>
      <el-form-item label="电话"><el-input v-model="form.phone" /></el-form-item>
      <el-form-item label="场馆"><el-input v-model="form.venue" /></el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="dialog = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="save">保存</el-button>
    </template>
  </el-dialog>

  <el-dialog v-model="credentialVisible" title="账号已创建" width="420px">
    <el-alert type="success" :closable="false" show-icon
              title="请把以下账号密码交给教练，首次登录后可在右上角修改密码。" />
    <el-descriptions :column="1" border style="margin-top: 14px">
      <el-descriptions-item label="姓名">{{ created.name }}</el-descriptions-item>
      <el-descriptions-item label="用户名">{{ created.username }}</el-descriptions-item>
      <el-descriptions-item label="初始密码">{{ created.password }}</el-descriptions-item>
    </el-descriptions>
    <template #footer>
      <el-button type="primary" @click="copyCredential">复制账号密码</el-button>
      <el-button @click="credentialVisible = false">知道了</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { useAuthStore } from '../../stores/auth'
import { api } from '../../api/client'

const auth = useAuthStore()
const isAdmin = computed(() => auth.isSystemAdmin)
const list = ref<any[]>([])
const loading = ref(false)
const saving = ref(false)
const dialog = ref(false)
const credentialVisible = ref(false)
const created = reactive({ name: '', username: '', password: '' })
const form = reactive<any>({
  id: null, name: '', username: '', password: '', role: 'COACH', phone: '', venue: '',
})

const ROLE_LABELS: Record<string, string> = {
  SYSTEM_ADMIN: '系统管理员', HEAD_COACH: '教练负责人', COACH: '教练',
}
const ROLE_TAGS: Record<string, 'danger' | 'warning' | 'primary'> = {
  SYSTEM_ADMIN: 'danger', HEAD_COACH: 'warning', COACH: 'primary',
}
const roleLabel = (role: string) => ROLE_LABELS[role] || role
const roleTag = (role: string) => ROLE_TAGS[role] || 'primary'

function formatTime(value: string) {
  return value ? value.replace('T', ' ').slice(0, 16) : '-'
}

async function load() {
  loading.value = true
  try {
    list.value = (await api.users.list()).data
  } finally {
    loading.value = false
  }
}

function open(row?: any) {
  if (row) {
    Object.assign(form, {
      id: row.id, name: row.name, username: row.username, password: '',
      role: row.role, phone: row.phone || '', venue: row.venue || '',
    })
  } else {
    Object.assign(form, {
      id: null, name: '', username: '', password: '',
      role: 'COACH', phone: '', venue: '',
    })
  }
  dialog.value = true
}

async function save() {
  if (!form.name.trim()) return ElMessage.warning('请填写姓名')
  if (!form.id && form.password && form.password.length < 6) return ElMessage.warning('密码至少 6 位')
  if (form.id && form.password && form.password.length < 6) return ElMessage.warning('密码至少 6 位')
  saving.value = true
  try {
    if (form.id) {
      const payload: any = {
        name: form.name, phone: form.phone || null, venue: form.venue || null,
      }
      if (isAdmin.value) {
        payload.role = form.role
        if (form.username) payload.username = form.username
      }
      if (form.password) payload.password = form.password
      await api.users.update(form.id, payload)
      ElMessage.success('已保存')
    } else {
      const payload: any = {
        name: form.name, role: isAdmin.value ? form.role : 'COACH',
        phone: form.phone || null, venue: form.venue || null,
      }
      if (form.username) payload.username = form.username
      if (form.password) payload.password = form.password
      const { data } = await api.users.create(payload)
      created.name = data.user?.name || form.name
      created.username = data.username
      created.password = data.initial_password
      credentialVisible.value = true
    }
    dialog.value = false
    await load()
  } catch {
    // 错误提示由统一拦截器处理。
  } finally {
    saving.value = false
  }
}

function copyCredential() {
  const text = `姓名：${created.name}\n用户名：${created.username}\n初始密码：${created.password}`
  navigator.clipboard?.writeText(text)
    .then(() => ElMessage.success('已复制'))
    .catch(() => ElMessage.warning('复制失败，请手动记录'))
}

function canDelete(row: any) {
  if (row.id === auth.user?.id) return false
  if (!isAdmin.value) return row.role === 'COACH'
  return row.role !== 'SYSTEM_ADMIN'
}

async function remove(row: any) {
  try {
    await ElMessageBox.confirm(`确定删除账号 ${row.name}？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  try {
    await api.users.remove(row.id)
    ElMessage.success('已删除')
    await load()
  } catch {}
}

onMounted(load)
</script>

<style scoped>
.card-head { display: flex; justify-content: space-between; align-items: center; }
</style>
