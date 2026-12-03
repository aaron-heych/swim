import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '../stores/auth'

const Layout = () => import('../views/Layout.vue')
const Login = () => import('../views/Login.vue')

// ===== Coach 菜单 =====
const coachChildren: RouteRecordRaw[] = [
  { path: '', redirect: '/coach/dashboard' },
  { path: 'dashboard', component: () => import('../views/coach/Dashboard.vue'), meta: { title: '工作台', icon: 'HomeFilled' } },
  { path: 'students', component: () => import('../views/coach/Students.vue'), meta: { title: '我的学员', icon: 'User' } },
  { path: 'schedule', component: () => import('../views/coach/Schedule.vue'), meta: { title: '我的课表', icon: 'Calendar' } },
  { path: 'guide', component: () => import('../views/coach/ShootingGuide.vue'), meta: { title: '拍摄规范', icon: 'Camera' } },
  { path: 'videos', component: () => import('../views/coach/Videos.vue'), meta: { title: '视频上传', icon: 'VideoCamera' } },
  { path: 'analysis/:id', component: () => import('../views/coach/AnalysisDetail.vue'), meta: { title: '分析详情', hidden: true } },
  { path: 'templates', component: () => import('../views/coach/Templates.vue'), meta: { title: '私有模板', icon: 'Medal' } },
]

// ===== Head Coach（教练负责人）菜单 =====
const headChildren: RouteRecordRaw[] = [
  { path: '', redirect: '/head/dashboard' },
  { path: 'dashboard', component: () => import('../views/head_coach/Dashboard.vue'), meta: { title: '教练看板', icon: 'DataAnalysis' } },
  { path: 'users', component: () => import('../views/head_coach/Users.vue'), meta: { title: '教练管理', icon: 'UserFilled' } },
  { path: 'students', component: () => import('../views/head_coach/Students.vue'), meta: { title: '团队学员', icon: 'User' } },
  { path: 'schedule', component: () => import('../views/coach/Schedule.vue'), meta: { title: '团队课表', icon: 'Calendar' } },
  { path: 'guide', component: () => import('../views/coach/ShootingGuide.vue'), meta: { title: '拍摄规范', icon: 'Camera' } },
  { path: 'videos', component: () => import('../views/head_coach/Videos.vue'), meta: { title: '团队视频', icon: 'VideoCamera' } },
  { path: 'analysis/:id', component: () => import('../views/coach/AnalysisDetail.vue'), meta: { title: '分析详情', hidden: true } },
  { path: 'templates', component: () => import('../views/head_coach/Templates.vue'), meta: { title: '标准库管理', icon: 'Medal' } },
]

// ===== 系统管理员菜单 =====
const adminChildren: RouteRecordRaw[] = [
  { path: '', redirect: '/admin/users' },
  { path: 'users', component: () => import('../views/head_coach/Users.vue'), meta: { title: '账号管理', icon: 'UserFilled' } },
  { path: 'templates', component: () => import('../views/coach/Templates.vue'), meta: { title: '公共模板', icon: 'Medal' } },
  { path: 'settings', component: () => import('../views/admin/Settings.vue'), meta: { title: '系统设置', icon: 'Setting' } },
]

const routes: RouteRecordRaw[] = [
  { path: '/login', component: Login, meta: { public: true } },
  { path: '/share/schedule/:token', component: () => import('../views/ShareSchedule.vue'), meta: { public: true } },
  { path: '/coach', component: Layout, children: coachChildren, meta: { roles: ['COACH'] } },
  { path: '/head', component: Layout, children: headChildren, meta: { roles: ['HEAD_COACH'] } },
  { path: '/admin', component: Layout, children: adminChildren, meta: { roles: ['SYSTEM_ADMIN'] } },
  { path: '/', redirect: '/login' },
  { path: '/:pathMatch(.*)*', component: () => import('../views/404.vue') },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 路由守卫（elderly-health-platform 经验：先查登录 → 再查角色 → 再查菜单隐藏）
router.beforeEach(async (to, _from, next) => {
  const auth = useAuthStore()

  if (to.meta.public) {
    if (auth.isLoggedIn && to.path === '/login') {
      return next(auth.homePath)
    }
    return next()
  }

  if (!auth.isLoggedIn) {
    ElMessage.warning('请先登录')
    return next({ path: '/login', query: { redirect: to.fullPath } })
  }

  // 自动 fetchMe 刷新（token 刚恢复时可能 user 还没）
  if (!auth.user) {
    try { await auth.fetchMe() } catch {
      auth.logout()
      return next('/login')
    }
  }

  const requiredRoles = to.matched.find(r => r.meta.roles)?.meta.roles as string[] | undefined
  if (requiredRoles && !requiredRoles.includes(auth.user!.role)) {
    ElMessage.error('无权访问此页面')
    return next(auth.homePath)
  }

  // 首次登录按角色跳默认路径
  if (to.path === '/') {
    return next(auth.homePath)
  }

  next()
})

export default router
