<template>
  <el-drawer
    v-model="visible"
    :title="`视频历史 · ${student?.name || ''}`"
    size="85%"
    destroy-on-close
  >
    <div class="drawer-toolbar">
      <span>共 {{ videos.length }} 个视频，展开每行可查看该视频的详细问题</span>
      <el-button :loading="loading" @click="load">刷新</el-button>
    </div>

    <el-table :data="tableRows" v-loading="loading" row-key="id">
      <el-table-column type="expand">
        <template #default="{ row }">
          <div class="run-detail">
            <template v-if="row.run?.status === 'DONE'">
              <el-alert
                v-if="row.run.score == null"
                type="warning"
                title="数据不足，未生成评分与技术结论"
                :description="row.run.summary"
                :closable="false"
                show-icon
                class="summary"
              />
              <el-alert
                v-else-if="row.run.summary"
                type="info"
                :title="row.run.summary"
                :closable="false"
                class="summary"
              />
              <div v-if="row.run.findings?.length" class="findings">
                <el-card v-for="(finding, index) in row.run.findings" :key="finding.id || index" shadow="never">
                  <template #header>
                    <div class="finding-head">
                      <el-tag :type="severityTag(finding.severity)" size="small">{{ finding.severity || '提示' }}优先</el-tag>
                      <strong>{{ finding.title }}</strong>
                    </div>
                  </template>
                  <p v-if="finding.evidence"><b>依据：</b>{{ finding.evidence }}</p>
                  <p v-if="finding.why"><b>影响：</b>{{ finding.why }}</p>
                  <p v-if="finding.fix"><b>改法：</b>{{ finding.fix }}</p>
                  <div v-if="finding.drills?.length">
                    <b>建议练习：</b>
                    <ul><li v-for="drill in finding.drills" :key="drill">{{ drill }}</li></ul>
                  </div>
                </el-card>
              </div>
              <el-empty v-else description="本次分析未发现明显问题" :image-size="70" />
            </template>
            <div v-else-if="row.run?.status === 'FAILED'">
              <el-alert type="error" title="解析失败" :description="errorSummary(row.run.error)" :closable="false" show-icon />
              <el-popover v-if="row.run.error" placement="bottom" width="620" trigger="click">
                <template #reference><el-button link type="primary">查看完整错误</el-button></template>
                <pre class="error-full">{{ row.run.error }}</pre>
              </el-popover>
            </div>
            <el-empty v-else description="完成解析后，这里会显示每个视频的问题" :image-size="70" />
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="title" label="视频标题" min-width="180" show-overflow-tooltip />
      <el-table-column label="上传时间" width="155">
        <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
      </el-table-column>
      <el-table-column label="泳姿" width="90">
        <template #default="{ row }">{{ strokeText(row.run?.stroke || row.stroke) }}</template>
      </el-table-column>
      <el-table-column label="最新状态" width="130">
        <template #default="{ row }">
          <el-tag v-if="row.run" :type="statusTag(row.run.status)" size="small">{{ statusText(row.run.status) }}</el-tag>
          <el-tag v-else type="info" size="small">未解析</el-tag>
          <div v-if="row.run?.status === 'FAILED'" class="error-summary">{{ errorSummary(row.run.error) }}</div>
        </template>
      </el-table-column>
      <el-table-column label="评分" width="75" align="center">
        <template #default="{ row }">{{ row.run?.score ?? '-' }}</template>
      </el-table-column>
      <el-table-column label="问题数" width="80" align="center">
        <template #default="{ row }">{{ row.run?.status === 'DONE' ? realFindingCount(row.run) : '-' }}</template>
      </el-table-column>
      <el-table-column label="操作" width="285" fixed="right">
        <template #default="{ row }">
          <el-button
            v-if="!row.run || row.run.status === 'FAILED'"
            link
            type="primary"
            :loading="retryingId === row.id"
            @click="reparse(row)"
          >{{ row.run ? '重新解析' : '开始解析' }}</el-button>
          <el-button v-if="row.run?.status === 'DONE'" link type="primary" @click="openDetail(row.run)">分析详情</el-button>
          <el-button
            v-if="row.run?.status === 'DONE'"
            link
            type="success"
            :loading="reportingId === row.id"
            @click="downloadReport(row)"
          >生成并下载报告</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-drawer>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '../api/client'
import { useAuthStore } from '../stores/auth'

const visible = defineModel<boolean>({ default: false })
const props = withDefaults(defineProps<{ student?: any | null }>(), { student: null })
const router = useRouter()
const auth = useAuthStore()
const videos = ref<any[]>([])
const runs = ref<any[]>([])
const loading = ref(false)
const retryingId = ref('')
const reportingId = ref('')

const runMap = computed(() => {
  const result: Record<string, any> = {}
  for (const run of runs.value) {
    if (!result[run.video_id] || run.created_at > result[run.video_id].created_at) {
      result[run.video_id] = run
    }
  }
  return result
})
const tableRows = computed(() => videos.value.map(video => ({
  ...video,
  run: runMap.value[video.id] || null,
})))

async function load() {
  if (!props.student?.id) return
  loading.value = true
  try {
    const [videoResponse, runResponse] = await Promise.all([
      api.videos.list(props.student.id),
      api.analysis.runs(props.student.id),
    ])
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

async function reparse(video: any) {
  const previous = video.run
  retryingId.value = video.id
  try {
    const { data } = await api.analysis.trigger({
      video_id: video.id,
      stroke: previous?.stroke || video.stroke || 'FREESTYLE',
      sex: previous?.sex || video.sex || (props.student?.gender === 'FEMALE' ? 'female' : 'male'),
      sample_fps: 15,
    })
    upsertRun(data)
    ElMessage.success('解析已重新启动')
    for (let i = 0; i < 90; i += 1) {
      await new Promise(resolve => setTimeout(resolve, 2000))
      const current = (await api.analysis.run(data.id)).data
      upsertRun(current)
      if (current.status === 'DONE' || current.status === 'FAILED') {
        if (current.status === 'DONE') ElMessage.success(`解析完成，评分 ${current.score ?? '-'} 分`)
        else ElMessage.error('解析失败，请展开视频查看原因')
        break
      }
    }
  } finally {
    retryingId.value = ''
  }
}

function openDetail(run: any) {
  visible.value = false
  router.push(`${auth.isHeadCoach ? '/head' : '/coach'}/analysis/${run.id}`)
}

async function downloadReport(video: any) {
  reportingId.value = video.id
  try {
    await api.reports.generate(video.run.id)
    const { data } = await api.reports.download(video.run.id)
    const url = URL.createObjectURL(new Blob([data], { type: 'application/pdf' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `${props.student?.name || '学员'}-${video.title}-分析报告.pdf`
    a.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
    ElMessage.success('报告已生成并下载')
  } finally {
    reportingId.value = ''
  }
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
const severityTag = (severity: string) => ({
  高: 'danger', 中: 'warning', 低: 'success',
}[severity] || 'info') as 'info' | 'warning' | 'success' | 'danger'

watch(visible, value => {
  if (value) void load()
})
</script>

<style scoped>
.drawer-toolbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; color: #606266; }
.run-detail { padding: 8px 24px 16px 48px; background: #fafafa; }
.summary { margin-bottom: 12px; white-space: normal; }
.findings { display: grid; gap: 10px; }
.finding-head { display: flex; align-items: center; gap: 8px; }
.run-detail p { margin: 6px 0; line-height: 1.6; }
.run-detail ul { margin: 6px 0; padding-left: 20px; }
.error-summary { margin-top: 4px; color: #f56c6c; font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.error-full { max-height: 420px; overflow: auto; white-space: pre-wrap; word-break: break-word; font-size: 12px; }
</style>
