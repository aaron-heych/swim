<template>
  <div class="login-wrap">
    <el-card class="login-card">
      <div class="brand">
        <img v-if="settings.logoUrl" :src="settings.logoUrl" class="logo-image" alt="logo" />
        <div v-else class="logo">🏊</div>
        <h1>{{ settings.siteName }}</h1>
        <p class="tag">MediaPipe × 教练诊断 × 黄金对比</p>
      </div>
      <el-form :model="form" :rules="rules" ref="formRef" label-width="0" size="large">
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="用户名" :prefix-icon="User" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="form.password" type="password" show-password
                    placeholder="密码" :prefix-icon="Lock" @keyup.enter="doLogin" />
        </el-form-item>
        <el-button type="primary" class="submit" :loading="loading" @click="doLogin">
          登录
        </el-button>
      </el-form>
      <div class="tips">
        <el-descriptions :column="1" size="small" border>
          <el-descriptions-item label="系统管理员">admin / admin123</el-descriptions-item>
          <el-descriptions-item label="教练负责人">headcoach / head123</el-descriptions-item>
          <el-descriptions-item label="教练">coach01 / coach123</el-descriptions-item>
        </el-descriptions>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import { useAuthStore } from '../stores/auth'
import { useSettingsStore } from '../stores/settings'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const settings = useSettingsStore()

const form = reactive({ username: '', password: '' })
const rules = {
  username: [{ required: true, message: '请输入用户名' }],
  password: [{ required: true, message: '请输入密码' }],
}
const formRef = ref()
const loading = ref(false)

async function doLogin() {
  await formRef.value.validate().catch(() => {})
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    ElMessage.success(`欢迎回来，${auth.user?.name}`)
    const redirect = (route.query.redirect as string) || auth.homePath
    router.replace(redirect)
  } finally {
    loading.value = false
  }
}

onMounted(() => settings.load())
</script>

<style scoped>
.login-wrap {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1565c0 0%, #0d47a1 50%, #0277bd 100%);
}
.login-card { width: 400px; border-radius: 16px; }
.brand { text-align: center; margin-bottom: 24px; }
.logo { font-size: 48px; line-height: 1; }
.logo-image { width: 72px; height: 72px; object-fit: contain; }
.tag { color: #90a4ae; font-size: 13px; margin-top: 4px; }
.submit { width: 100%; }
.tips { margin-top: 16px; }
</style>
