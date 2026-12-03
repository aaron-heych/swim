<template>
  <el-container class="layout">
    <el-aside width="220px" class="aside">
      <div class="brand">
        <img v-if="settings.logoUrl" :src="settings.logoUrl" class="brand-logo" alt="logo" />
        <div v-else class="logo">🏊</div>
        <div class="name">{{ settings.siteName }}</div>
      </div>
      <el-menu :default-active="activeMenu" :router="true" background-color="#1e3a5f"
               text-color="#c8d6e5" active-text-color="#409EFF">
        <template v-for="item in menu" :key="item.path">
          <el-menu-item :index="item.path">
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.title }}</span>
          </el-menu-item>
        </template>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="header">
        <div class="crumbs">
          <span class="role-badge">{{ roleLabel }}</span>
          <span class="user">{{ auth.user?.name }}</span>
        </div>
        <el-dropdown>
          <el-button link type="primary">
            <el-icon><UserFilled /></el-icon>
            {{ auth.user?.username }}
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item @click="openPassword">修改密码</el-dropdown-item>
              <el-dropdown-item divided @click="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main class="main">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>

    <el-dialog v-model="passwordVisible" title="修改密码" width="420px">
      <el-form :model="passwordForm" label-width="90px">
        <el-form-item label="原密码">
          <el-input v-model="passwordForm.old_password" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="passwordForm.new_password" type="password" show-password placeholder="至少 6 位" />
        </el-form-item>
        <el-form-item label="确认密码">
          <el-input v-model="passwordForm.confirm" type="password" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="passwordVisible = false">取消</el-button>
        <el-button type="primary" :loading="passwordSaving" @click="submitPassword">保存</el-button>
      </template>
    </el-dialog>
  </el-container>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '../stores/auth'
import { useSettingsStore } from '../stores/settings'
import { api } from '../api/client'

const auth = useAuthStore()
const settings = useSettingsStore()
const route = useRoute()
const router = useRouter()

const menuBase = computed(() => {
  if (auth.isSystemAdmin) return '/admin'
  if (auth.isHeadCoach) return '/head'
  return '/coach'
})

const menu = computed(() => {
  const children = route.matched.find(r => r.path === menuBase.value)?.children || []
  return children
    .filter(c => !c.meta?.hidden)
    .map(c => ({
      path: `${menuBase.value}${c.path === '' ? '/dashboard' : '/' + c.path}`,
      title: c.meta?.title as string,
      icon: c.meta?.icon as string || 'Menu',
    }))
})

const activeMenu = computed(() => route.path)

const ROLE_LABELS: Record<string, string> = {
  SYSTEM_ADMIN: '系统管理员',
  HEAD_COACH: '教练负责人',
  COACH: '教练',
}
const roleLabel = computed(() => ROLE_LABELS[auth.user?.role || ''] || '教练')

const passwordVisible = ref(false)
const passwordSaving = ref(false)
const passwordForm = reactive({ old_password: '', new_password: '', confirm: '' })

function openPassword() {
  Object.assign(passwordForm, { old_password: '', new_password: '', confirm: '' })
  passwordVisible.value = true
}

async function submitPassword() {
  if (!passwordForm.old_password || !passwordForm.new_password) {
    ElMessage.warning('请填写原密码和新密码')
    return
  }
  if (passwordForm.new_password.length < 6) {
    ElMessage.warning('新密码至少 6 位')
    return
  }
  if (passwordForm.new_password !== passwordForm.confirm) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }
  passwordSaving.value = true
  try {
    await api.changePassword({
      old_password: passwordForm.old_password,
      new_password: passwordForm.new_password,
    })
    ElMessage.success('密码已修改')
    passwordVisible.value = false
  } catch {
    // 错误提示由统一拦截器处理。
  } finally {
    passwordSaving.value = false
  }
}

function logout() {
  auth.logout()
  router.replace('/login')
}

onMounted(() => settings.load())
</script>

<style>
.layout { height: 100vh; }
.aside { background: #1e3a5f; color: white; }
.aside .brand {
  height: 64px; display: flex; align-items: center; gap: 10px;
  padding: 0 16px; color: white; font-weight: 600; font-size: 16px;
  border-bottom: 1px solid rgba(255,255,255,.1);
}
.aside .brand .logo { font-size: 30px; }
.aside .brand-logo { width: 34px; height: 34px; object-fit: contain; border-radius: 6px; background: #fff; }
.aside .brand .name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.aside .el-menu { border-right: none; }
.header {
  display: flex; justify-content: space-between; align-items: center;
  border-bottom: 1px solid #ebeef5; background: white;
}
.header .role-badge {
  padding: 3px 10px; border-radius: 10px; font-size: 12px;
  background: #e3f2fd; color: #1565c0; margin-right: 12px;
}
.header .user { color: #666; }
.main { background: #f5f7fa; padding: 20px; overflow: auto; }
.fade-enter-active, .fade-leave-active { transition: opacity .2s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>
