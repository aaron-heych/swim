import axios, { type AxiosInstance, type InternalAxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '../stores/auth'

const client: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api/v1',
  timeout: 60_000,
})

client.interceptors.request.use((cfg: InternalAxiosRequestConfig) => {
  const auth = useAuthStore()
  if (auth.token) {
    cfg.headers.Authorization = `Bearer ${auth.token}`
  }
  return cfg
})

client.interceptors.response.use(
  (res) => res,
  (err) => {
    const status = err?.response?.status
    const msg = err?.response?.data?.detail || err?.message || '网络异常'
    if (status === 401) {
      const auth = useAuthStore()
      auth.logout()
      ElMessage.error('登录已过期，请重新登录')
      window.location.href = '/login'
    } else if (status === 403) {
      ElMessage.error('权限不足，无法访问此资源')
    } else {
      ElMessage.error(msg)
    }
    return Promise.reject(err)
  }
)

export default client

// ---- API 便捷方法 ----
export const api = {
  login: (username: string, password: string) =>
    client.post('/auth/login', { username, password }),
  me: () => client.get('/auth/me'),
  updateMe: (data: any) => client.patch('/auth/me', data),
  changePassword: (data: { old_password: string; new_password: string }) =>
    client.post('/auth/password', data),

  // 系统设置
  settings: {
    public: () => client.get('/settings/public'),
    get: () => client.get('/settings'),
    update: (data: any) => client.patch('/settings', data),
    uploadLogo: (form: FormData) =>
      client.post('/settings/logo', form, { headers: { 'Content-Type': 'multipart/form-data' } }),
    uploadGuideExample: (form: FormData) =>
      client.post('/settings/guide-examples', form, { headers: { 'Content-Type': 'multipart/form-data' } }),
    removeGuideExample: (params: { stroke: string; view: string; kind: string }) =>
      client.delete('/settings/guide-examples', { params }),
  },

  // 场馆
  venues: {
    list: (includeInactive = false) =>
      client.get('/venues', { params: includeInactive ? { include_inactive: true } : {} }),
    create: (data: any) => client.post('/venues', data),
    update: (id: string, data: any) => client.patch(`/venues/${id}`, data),
    remove: (id: string) => client.delete(`/venues/${id}`),
  },

  // 课表
  schedules: {
    list: (params: any) => client.get('/schedules', { params }),
    create: (data: any) => client.post('/schedules', data),
    update: (id: string, data: any) => client.patch(`/schedules/${id}`, data),
    remove: (id: string) => client.delete(`/schedules/${id}`),
  },

  // 课表分享
  shares: {
    list: () => client.get('/schedule-shares'),
    create: (data: any) => client.post('/schedule-shares', data),
    remove: (id: string) => client.delete(`/schedule-shares/${id}`),
  },
  publicSchedule: (token: string, params: any) =>
    client.get(`/public/schedules/${token}`, { params }),

  // 工作台
  dashboard: {
    summary: () => client.get('/dashboard/summary'),
  },

  // coach 管理
  users: {
    list: (role?: string) => client.get('/users', { params: role ? { role } : {} }),
    create: (data: any) => client.post('/users', data),
    update: (id: string, data: any) => client.patch(`/users/${id}`, data),
    remove: (id: string) => client.delete(`/users/${id}`),
  },

  // 学员
  students: {
    graduate: (id: string, data: any) => client.post(`/students/${id}/graduate`, data),
    certificate: (id: string) =>
      client.get(`/students/${id}/certificate`, { responseType: 'blob', timeout: 120_000 }),
    list: (params: { keyword?: string; coachId?: string; status?: string; venueId?: string } = {}) =>
      client.get('/students', {
        params: {
          keyword: params.keyword || undefined,
          coach_id: params.coachId || undefined,
          status: params.status || undefined,
          venue_id: params.venueId || undefined,
        },
      }),
    get: (id: string) => client.get(`/students/${id}`),
    create: (data: any) => client.post('/students', data),
    update: (id: string, data: any) => client.patch(`/students/${id}`, data),
    remove: (id: string) => client.delete(`/students/${id}`),
  },

  // 视频（multipart）
  uploadVideo: (form: FormData) =>
    client.post('/videos', form, { headers: { 'Content-Type': 'multipart/form-data' } }),
  videos: {
    list: (studentId?: string) =>
      client.get('/videos', { params: studentId ? { student_id: studentId } : {} }),
    remove: (id: string) => client.delete(`/videos/${id}`),
  },

  // 分析
  analysis: {
    trigger: (data: any) => client.post('/analysis/trigger', data),
    runs: (studentId?: string) =>
      client.get('/analysis/runs', { params: studentId ? { student_id: studentId } : {} }),
    run: (id: string) => client.get(`/analysis/runs/${id}`),
    overlay: (id: string) => client.get(`/analysis/runs/${id}/overlay`),
    keyframes: (id: string, templateId?: string) =>
      client.get(`/analysis/runs/${id}/keyframes`, {
        params: templateId ? { template_id: templateId } : {},
        timeout: 120_000,
      }),
    compare: (data: any) => client.post('/analysis/compare', data),
  },

  // 模板
  templates: {
    list: () => client.get('/templates'),
    create: (data: any) => client.post('/templates', data),
    update: (id: string, data: any) => client.patch(`/templates/${id}`, data),
    attachVideo: (id: string, form: FormData) =>
      client.post(`/templates/${id}/video`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 300_000,
      }),
    setVisibility: (id: string, vis: string) =>
      client.patch(`/templates/${id}/visibility?visibility=${vis}`, {}),
    pdf: (id: string) =>
      client.get(`/templates/${id}/pdf`, { responseType: 'blob', timeout: 120_000 }),
    remove: (id: string) => client.delete(`/templates/${id}`),
    referenceOptions: (stroke: string) =>
      client.get('/templates/reference-options', { params: { stroke } }),
    overlay: (id: string) =>
      client.get(`/templates/${id}/overlay`, { timeout: 120_000 }),
    keyframes: (id: string) => client.get(`/templates/${id}/keyframes`),
    saveKeyframe: (id: string, data: any) =>
      client.post(`/templates/${id}/keyframes`, data, { timeout: 120_000 }),
    updateKeyframe: (id: string, keyframeId: string, data: any) =>
      client.patch(`/templates/${id}/keyframes/${keyframeId}`, data),
    removeKeyframe: (id: string, keyframeId: string) =>
      client.delete(`/templates/${id}/keyframes/${keyframeId}`),
  },

  // 报告
  reports: {
    generate: (runId: string, templateId?: string) =>
      client.post(`/reports/generate/${runId}`, null, { params: templateId ? { template_id: templateId } : {} }),
    download: (runId: string) =>
      client.get(`/reports/download/${runId}`, { responseType: 'blob', timeout: 120_000 }),
    downloadUrl: (runId: string) => `${client.defaults.baseURL}/reports/download/${runId}`,
  },
}
