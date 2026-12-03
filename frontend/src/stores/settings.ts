import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api } from '../api/client'

const DEFAULT_SITE_NAME = 'SVA 游泳教练分析平台'

export const useSettingsStore = defineStore('settings', () => {
  const siteName = ref(DEFAULT_SITE_NAME)
  const logoUrl = ref('')
  const loaded = ref(false)

  async function load(force = false) {
    if (loaded.value && !force) return
    try {
      const { data } = await api.settings.public()
      siteName.value = data.site_name || DEFAULT_SITE_NAME
      logoUrl.value = data.logo_url || ''
    } catch {
      // 公共设置读取失败时使用默认品牌。
    }
    loaded.value = true
  }

  function set(data: { site_name?: string; logo_url?: string | null }) {
    if (data.site_name) siteName.value = data.site_name
    if (data.logo_url !== undefined) logoUrl.value = data.logo_url || ''
    loaded.value = true
  }

  return { siteName, logoUrl, loaded, load, set }
})
