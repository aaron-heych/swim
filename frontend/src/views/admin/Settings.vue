<template>
  <div>
    <el-card v-loading="loading">
      <template #header>系统设置</template>
      <el-form label-width="110px" style="max-width: 620px">
        <el-form-item label="系统名称">
          <el-input v-model="form.site_name" maxlength="64" placeholder="显示在登录页与侧边栏" />
        </el-form-item>
        <el-form-item label="系统 Logo">
          <div class="logo-row">
            <div class="logo-preview">
              <img v-if="settings.logoUrl" :src="settings.logoUrl" alt="logo" />
              <span v-else>🏊</span>
            </div>
            <el-button :loading="uploading" @click="pickLogo">上传 Logo</el-button>
            <span class="hint">支持 png / jpg / jpeg / webp / svg</span>
          </div>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="saving" @click="saveName">保存系统名称</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card style="margin-top: 16px">
      <template #header>
        <div class="card-head">
          <span>拍摄规范示例视频</span>
          <span class="hint">单个视频 ≤100MB，支持 mp4 / mov / avi / mkv / webm</span>
        </div>
      </template>
      <p class="desc">为每种泳姿上传水上/水下机位的正确与错误示范，教练「拍摄规范」页会即时展示；再次上传会替换原视频。</p>
      <div class="guide-grid">
        <div v-for="stroke in STROKES" :key="stroke.key" class="guide-stroke">
          <div class="guide-stroke-title">{{ stroke.name }}</div>
          <div v-for="view in VIEWS" :key="view.key" class="guide-view">
            <div class="guide-view-title">{{ view.name }}</div>
            <div v-for="kind in KINDS" :key="kind.key" class="guide-slot">
              <el-tag size="small" :type="kind.key === 'correct' ? 'success' : 'danger'" effect="plain">
                {{ kind.name }}
              </el-tag>
              <template v-if="exampleOf(stroke.key, view.key, kind.key)">
                <el-link
                  type="primary"
                  :underline="false"
                  class="slot-title"
                  @click="playExampleByKey(stroke.key, view.key, kind.key)"
                >
                  {{ exampleTitle(stroke.key, view.key, kind.key) }}
                </el-link>
                <span class="slot-actions">
                  <el-button
                    size="small"
                    text
                    :loading="uploadingKey === slotKey(stroke.key, view.key, kind.key)"
                    @click="pickGuideVideo(stroke.key, view.key, kind.key)"
                  >替换</el-button>
                  <el-button size="small" text type="danger" @click="removeGuideVideo(stroke.key, view.key, kind.key)">删除</el-button>
                </span>
              </template>
              <el-button
                v-else
                size="small"
                :loading="uploadingKey === slotKey(stroke.key, view.key, kind.key)"
                @click="pickGuideVideo(stroke.key, view.key, kind.key)"
              >上传视频</el-button>
            </div>
          </div>
        </div>
      </div>
    </el-card>

    <el-card style="margin-top: 16px">
      <template #header>账号与模板</template>
      <p class="desc">账号管理请在左侧「账号管理」中创建负责人、教练账号并重置密码。</p>
      <p class="desc">四个泳姿各 10 课的预制模板会在教练首次打开模板页时自动生成私有副本，教练可自行修改。</p>
    </el-card>

    <el-dialog v-model="playerVisible" :title="player.title" width="720px" destroy-on-close>
      <video v-if="player.url" :src="player.url" controls autoplay class="player" />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../../api/client'
import { useSettingsStore } from '../../stores/settings'

type GuideEntry = { url: string; title: string; size?: number }

const STROKES = [
  { key: 'FREESTYLE', name: '自由泳' },
  { key: 'BREASTSTROKE', name: '蛙泳' },
  { key: 'BACKSTROKE', name: '仰泳' },
  { key: 'BUTTERFLY', name: '蝶泳' },
]
const VIEWS = [
  { key: 'above', name: '水上机位' },
  { key: 'below', name: '水下机位' },
]
const KINDS = [
  { key: 'correct', name: '正确示范' },
  { key: 'wrong', name: '错误示范' },
]
const MAX_GUIDE_SIZE = 100 * 1024 * 1024

const settings = useSettingsStore()
const loading = ref(false)
const saving = ref(false)
const uploading = ref(false)
const form = reactive({ site_name: '' })
const guide = ref<Record<string, Record<string, Record<string, GuideEntry>>>>({})
const uploadingKey = ref('')
const playerVisible = ref(false)
const player = reactive({ url: '', title: '' })

function slotKey(stroke: string, view: string, kind: string) {
  return `${stroke}-${view}-${kind}`
}

function exampleOf(stroke: string, view: string, kind: string): GuideEntry | undefined {
  return guide.value[stroke]?.[view]?.[kind]
}

async function load() {
  loading.value = true
  try {
    const { data } = await api.settings.get()
    form.site_name = data.site_name || ''
    guide.value = data.guide_examples || {}
    settings.set(data)
  } finally {
    loading.value = false
  }
}

function exampleTitle(stroke: string, view: string, kind: string): string {
  return exampleOf(stroke, view, kind)?.title || ''
}

function playExampleByKey(stroke: string, view: string, kind: string) {
  const item = exampleOf(stroke, view, kind)
  if (!item) return
  player.url = item.url
  player.title = item.title
  playerVisible.value = true
}

function pickGuideVideo(stroke: string, view: string, kind: string) {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = 'video/mp4,video/quicktime,video/x-msvideo,video/x-matroska,video/webm,.mp4,.mov,.avi,.mkv,.webm'
  input.onchange = async () => {
    const file = input.files?.[0]
    if (!file) return
    if (file.size > MAX_GUIDE_SIZE) {
      ElMessage.warning('示例视频不能超过 100MB')
      return
    }
    const fd = new FormData()
    fd.append('stroke', stroke)
    fd.append('view', view)
    fd.append('kind', kind)
    fd.append('file', file)
    uploadingKey.value = slotKey(stroke, view, kind)
    try {
      const { data } = await api.settings.uploadGuideExample(fd)
      guide.value = data.guide_examples || {}
      ElMessage.success('示例视频已保存')
    } catch {
      // 错误提示由拦截器处理。
    } finally {
      uploadingKey.value = ''
    }
  }
  input.click()
}

async function removeGuideVideo(stroke: string, view: string, kind: string) {
  try {
    await ElMessageBox.confirm('确定删除该示例视频？', '提示', { type: 'warning' })
  } catch {
    return
  }
  try {
    const { data } = await api.settings.removeGuideExample({ stroke, view, kind })
    guide.value = data.guide_examples || {}
    ElMessage.success('已删除')
  } catch {
    // 错误提示由拦截器处理。
  }
}

async function saveName() {
  if (!form.site_name.trim()) {
    ElMessage.warning('系统名称不能为空')
    return
  }
  saving.value = true
  try {
    const { data } = await api.settings.update({ site_name: form.site_name.trim() })
    settings.set(data)
    ElMessage.success('系统名称已保存')
  } catch {
    // 错误提示由拦截器处理。
  } finally {
    saving.value = false
  }
}

function pickLogo() {
  const input = document.createElement('input')
  input.type = 'file'
  input.accept = 'image/png,image/jpeg,image/webp,image/svg+xml'
  input.onchange = async () => {
    const file = input.files?.[0]
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    uploading.value = true
    try {
      const { data } = await api.settings.uploadLogo(fd)
      settings.set(data)
      ElMessage.success('Logo 已更新')
    } catch {
      // 错误提示由拦截器处理。
    } finally {
      uploading.value = false
    }
  }
  input.click()
}

onMounted(load)
</script>

<style scoped>
.logo-row { display: flex; align-items: center; gap: 14px; }
.logo-preview {
  width: 56px; height: 56px; border-radius: 10px; background: #f5f7fa;
  display: flex; align-items: center; justify-content: center; font-size: 28px;
  border: 1px solid #ebeef5; overflow: hidden;
}
.logo-preview img { width: 100%; height: 100%; object-fit: contain; }
.hint { color: #909399; font-size: 12px; }
.desc { color: #606266; line-height: 1.8; margin: 0 0 8px; }
.card-head { display: flex; justify-content: space-between; align-items: center; gap: 12px; }
.guide-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 12px; }
.guide-stroke { border: 1px solid #ebeef5; border-radius: 8px; padding: 10px 12px; background: #fafcff; }
.guide-stroke-title { font-weight: 600; color: #1565c0; margin-bottom: 6px; }
.guide-view { margin-top: 8px; }
.guide-view-title { font-size: 12px; color: #909399; margin-bottom: 4px; }
.guide-slot {
  display: flex; align-items: center; gap: 8px;
  padding: 6px 8px; margin-bottom: 6px;
  background: #fff; border: 1px solid #ebeef5; border-radius: 6px;
}
.slot-title { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex: 1; }
.slot-actions { display: flex; align-items: center; margin-left: auto; }
.player { width: 100%; border-radius: 8px; background: #000; }
</style>
