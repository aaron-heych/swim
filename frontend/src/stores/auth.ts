import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api } from '../api/client'

export type Role = 'SYSTEM_ADMIN' | 'HEAD_COACH' | 'COACH'

export interface User {
  id: string
  username: string
  name: string
  role: Role
  phone?: string
  venue?: string
  default_venue_id?: string | null
  default_venue_name?: string | null
  manager_id?: string | null
  manager_name?: string | null
}

const LS_TOKEN = 'sva_token'
const LS_USER = 'sva_user'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string>(localStorage.getItem(LS_TOKEN) || '')
  const user = ref<User | null>(
    (() => {
      try { return JSON.parse(localStorage.getItem(LS_USER) || 'null') } catch { return null }
    })()
  )

  const isLoggedIn = computed(() => !!token.value && !!user.value)
  const isSystemAdmin = computed(() => user.value?.role === 'SYSTEM_ADMIN')
  const isHeadCoach = computed(() => user.value?.role === 'HEAD_COACH')
  const homePath = computed(() => {
    if (isSystemAdmin.value) return '/admin/users'
    if (isHeadCoach.value) return '/head/dashboard'
    return '/coach/dashboard'
  })

  async function login(username: string, password: string) {
    const { data } = await api.login(username, password)
    token.value = data.token
    localStorage.setItem(LS_TOKEN, data.token)
    try { await fetchMe() } catch {}
  }

  async function fetchMe() {
    const { data } = await api.me()
    user.value = data as User
    localStorage.setItem(LS_USER, JSON.stringify(data))
  }

  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem(LS_TOKEN)
    localStorage.removeItem(LS_USER)
  }

  return { token, user, isLoggedIn, isSystemAdmin, isHeadCoach, homePath, login, fetchMe, logout }
})
