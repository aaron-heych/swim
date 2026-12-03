<template>
  <el-card>
    <template #header>
      <div class="card-head">
        <span>视频上传与分析</span>
        <el-button type="primary" :icon="UploadFilled" :disabled="!students.length" @click="uploadVisible = true">
          独立上传视频
        </el-button>
      </div>
    </template>

    <el-alert v-if="!students.length" type="warning" :closable="false" show-icon class="tip">
      还没有学员，请先到「我的学员」添加学员。也可以直接在学员列表的每一行上传视频。
    </el-alert>
    <el-alert v-else type="info" :closable="false" show-icon class="tip"
              title="上传成功后会自动解析，无需再次点击；每个视频的详细问题可在学员的「视频历史」中展开查看。" />

    <el-table :data="videos" v-loading="loading">
      <el-table-column prop="title" label="标题" min-width="190" show-overflow-tooltip />
      <el-table-column prop="student_id" label="学员" width="110">
        <template #default="{ row }">{{ studentMap[row.student_id]?.name || '-' }}</template>
      </el-table-column>
      <el-table-column label="上传时间" width="155">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column prop="duration_sec" label="时长" width="80">
        <template #default="{ row }">{{ row.duration_sec == null ? '-' : `${row.duration_sec}s` }}</template>
      </el-table-column>
      <el-table-column label="泳姿" width="90">
        <template #default="{ row }">{{ strokeText(runMap[row.id]?.stroke || row.stroke) }}</template>
      </el-table-column>
      <el-table-column label="最近分析" min-width="190">
        <template #default="{ row }">
          <template v-if="runMap[row.id]">
            <el-tag :type="statusTag(runMap[row.id].status)" size="small">{{ statusText(runMap[row.id].status) }}</el-tag>
            <span v-if="runMap[row.id].score != null" class="score">{{ runMap[row.id].score }} 分</span>
            <span v-else-if="runMap[row.id].status === 'DONE'" class="quality-hint">数据不足</span>
            <span v-if="runMap[row.id].status === 'DONE'" class="finding-count">
              {{ realFindingCount(runMap[row.id]) }} 个问题
            </span>
            <div v-if="runMap[row.id].status === 'FAILED'" class="error-summary">
              {{ errorSummary(runMap[row.id].error) }}
            </div>
          </template>
          <el-tag v-else type="info" size="small">未解析</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="220" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="!runMap[row.id] || runMap[row.id].status === 'FAILED'"
            link
            type="primary"
            :loading="retryingId === row.id"
            :disabled="!!retryingId"
            @click="triggerAnalysis(row)"
          >{{ runMap[row.id] ? '重新解析' : '开始解析' }}</el-button>
          <el-button v-if="runMap[row.id]?.status === 'DONE'" link type="primary" @click="openDetail(runMap[row.id])">
            分析详情
          </el-button>
          <el-button link type="danger" @click="removeVideo(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-card>

  <VideoUploadDialog v-model="uploadVisible" @uploaded="load" @finished="load" />
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { api } from '../../api/client'
import { useAuthStore } from '../../stores/auth'
import VideoUploadDialog from '../../components/VideoUploadDialog.vue'

const router = useRouter()
const auth = useAuthStore()
const students = ref<any[]>([])
const videos = ref<any[]>([])
const runs = ref<any[]>([])
const uploadVisible = ref(false)
const loading = ref(false)
const retryingId = ref('')

const studentMap = computed(() => Object.fromEntries(students.value.map(item => [item.id, item])))
const runMap = computed(() => {
  const result: Record<string, any> = {}
  for (const run of runs.value) {
    if (!result[run.video_id] || run.created_at > result[run.video_id].created_at) result[run.video_id] = run
  }
  return result
})

async function load() {
  loading.value = true
  try {
    const [studentResponse, videoResponse, runResponse] = await Promise.all([
      api.students.list(), api.videos.list(), api.analysis.runs(),
    ])
    students.value = studentResponse.data
    videos.value = videoResponse.data
    runs.value = runResponse.data
  } finally {
    loading.value = false
  }
}

function upsertRun(run: any) {
  const index = runs.value.findIndex(item => item.id === run.id)
  if (index >= 0) runs.value[index] = run
  else runs.value.unshift(run)
}

async function triggerAnalysis(video: any) {
  if (retryingId.value) return
  retryingId.value = video.id
  try {
    const previous = runMap.value[video.id]
    const student = studentMap.value[video.student_id]
    const { data } = await api.analysis.trigger({
      video_id: video.id,
      stroke: previous?.stroke || video.stroke || 'FREESTYLE',
      sex: previous?.sex || video.sex || (student?.gender === 'FEMALE' ? 'female' : 'male'),
      sample_fps: 15,
    })
    upsertRun(data)
    ElMessage.success('解析已启动')
    for (let i = 0; i < 90; i += 1) {
      await new Promise(resolve => setTimeout(resolve, 2000))
      const current = (await api.analysis.run(data.id)).data
      upsertRun(current)
      if (current.status === 'DONE' || current.status === 'FAILED') {
        if (current.status === 'DONE') ElMessage.success(`解析完成，评分 ${current.score ?? '-'} 分`)
        else ElMessage.error('解析失败，请查看失败原因')
        break
      }
    }
  } finally {
    retryingId.value = ''
    await load()
  }
}

function openDetail(run: any) {
  router.push(`${auth.isHeadCoach ? '/head' : '/coach'}/analysis/${run.id}`)
}

async function removeVideo(row: any) {
  try {
    await ElMessageBox.confirm(`确定删除视频 ${row.title}？`, '提示', { type: 'warning' })
  } catch {
    return
  }
  try {
    await api.videos.remove(row.id)
    ElMessage.success('已删除')
    await load()
  } catch {}
}

const realFindingCount = (run: any) =>
  (run?.findings || []).filter((f: any) => !['data_quality', 'no_stroke'].includes(f.id)).length

const formatTime = (value: string) => value ? value.replace('T', ' ').slice(0, 16) : '-'
const errorSummary = (value?: string) => (value || '未知错误').split('\n')[0]
const strokeText = (stroke?: string) => ({
  FREESTYLE: '自由泳', BREASTSTROKE: '蛙泳', BACKSTROKE: '仰泳', BUTTERFLY: '蝶泳', MIXED: '混合',
}[stroke || ''] || '-')
const statusTag = (status: string) => ({
  PENDING: 'info', RUNNING: 'warning', DONE: 'success', FAILED: 'danger',
}[status] || 'info') as 'info' | 'warning' | 'success' | 'danger'
const statusText = (status: string) => ({
  PENDING: '待解析', RUNNING: '解析中', DONE: '已完成', FAILED: '失败',
}[status] || status)

onMounted(load)
</script>

<style scoped>
.card-head { display: flex; justify-content: space-between; align-items: center; }
.tip { margin-bottom: 16px; }
.score { margin-left: 8px; color: #2e7d32; font-weight: 600; }
.finding-count { margin-left: 8px; color: #606266; }
.quality-hint { margin-left: 8px; color: #e6a23c; }
.error-summary { margin-top: 4px; color: #f56c6c; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
