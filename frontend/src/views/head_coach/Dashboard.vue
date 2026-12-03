<template>
  <div>
    <el-row :gutter="16">
      <el-col :span="8">
        <el-card shadow="hover">
          <div class="stat">
            <div class="num" style="color: #2e7d32">{{ summary.learning_students }}/{{ summary.total_students }}</div>
            <div class="lbl">团队学员（学习中 / 全部）</div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover">
          <div class="stat">
            <div class="num" style="color: #1565c0">{{ summary.coach_count ?? 0 }}</div>
            <div class="lbl">团队教练（不含本人）</div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover">
          <div class="stat">
            <div class="num" style="color: #6a1b9a">{{ summary.today_lessons }}</div>
            <div class="lbl">今日课程</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-card style="margin-top: 16px">
      <template #header>
        <div class="card-head">
          <span>团队在训学员（含本人）</span>
          <el-button type="primary" text @click="$router.push('/head/students')">查看团队学员 →</el-button>
        </div>
      </template>
      <el-table :data="summary.recent_students" v-loading="loading" empty-text="还没有在训学员" size="small">
        <el-table-column prop="name" label="姓名" width="90" />
        <el-table-column label="归属教练" width="110">
          <template #default="{ row }">{{ row.coach_name || '-' }}</template>
        </el-table-column>
        <el-table-column label="场馆" min-width="120">
          <template #default="{ row }">{{ row.venue_name || '未设置' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="80">
          <template #default="{ row }">
            <el-tag :type="row.status === 'GRADUATED' ? 'info' : 'success'" size="small">
              {{ row.status === 'GRADUATED' ? '已结业' : '学习中' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="加入时间" width="140">
          <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-card style="margin-top: 16px">
      <template #header>
        <div class="card-head">
          <span>未来两周团队课表（按周）</span>
          <el-button type="primary" text @click="$router.push('/head/schedule')">去排课 →</el-button>
        </div>
      </template>
      <div v-loading="loading" class="calendar">
        <div v-for="(week, wi) in calendarWeeks" :key="wi" class="week">
          <div class="week-caption">第 {{ wi + 1 }} 周（{{ week.caption }}）</div>
          <div class="week-grid">
            <div v-for="day in week.days" :key="day.key" class="day-col" :class="{ today: day.isToday }">
              <div class="day-head">
                <span>{{ day.weekday }}</span>
                <small>{{ day.label }}</small>
              </div>
              <div class="day-body">
                <div v-for="lesson in day.items" :key="lesson.id" class="lesson" :class="statusClass(lesson.status)">
                  <div class="lesson-time">{{ timeRange(lesson) }}</div>
                  <div class="lesson-title">{{ lesson.title }}</div>
                  <div class="lesson-meta">
                    <span>{{ lesson.coach_name }}</span>
                    <span v-if="lesson.stroke">{{ strokeLabel(lesson.stroke) }}</span>
                  </div>
                </div>
                <div v-if="!day.items.length" class="no-lesson">无课程</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </el-card>

    <el-dialog v-model="venueVisible" title="创建游泳馆基本信息" width="480px"
               :close-on-click-modal="false" :show-close="false">
      <el-alert type="info" :closable="false" show-icon
                title="首次使用请先填写游泳馆信息，创建后即可进入首页。" style="margin-bottom: 16px" />
      <el-form :model="venueForm" label-width="90px">
        <el-form-item label="游泳馆名称" required>
          <el-input v-model="venueForm.name" maxlength="128" placeholder="例如：星光游泳馆" />
        </el-form-item>
        <el-form-item label="地址">
          <el-input v-model="venueForm.address" maxlength="255" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="venueForm.note" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button type="primary" :loading="venueSaving" @click="createVenue">创建并进入首页</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { api } from '../../api/client'
import { useAuthStore } from '../../stores/auth'

const auth = useAuthStore()
const summary = reactive<any>({
  learning_students: 0,
  total_students: 0,
  today_lessons: 0,
  coach_count: 0,
  recent_students: [],
  upcoming_schedule: [],
})
const loading = ref(false)
const venueVisible = ref(false)
const venueSaving = ref(false)
const venueForm = reactive({ name: '', address: '', note: '' })

async function createVenue() {
  if (!venueForm.name.trim()) {
    ElMessage.warning('请填写游泳馆名称')
    return
  }
  venueSaving.value = true
  try {
    const { data } = await api.venues.create({
      name: venueForm.name.trim(),
      kind: 'POOL',
      address: venueForm.address || null,
      note: venueForm.note || null,
    })
    await api.updateMe({ default_venue_id: data.id })
    await auth.fetchMe()
    venueVisible.value = false
    ElMessage.success('游泳馆已创建')
    await load()
  } catch {
    // 错误提示由统一拦截器处理。
  } finally {
    venueSaving.value = false
  }
}

const strokes: Record<string, string> = {
  FREESTYLE: '自由泳', BREASTSTROKE: '蛙泳', BACKSTROKE: '仰泳', BUTTERFLY: '蝶泳', MIXED: '混合',
}
const strokeLabel = (value: string) => strokes[value] || value

function pad(value: number) { return String(value).padStart(2, '0') }
function formatDate(date: Date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}
function formatTime(value: string) {
  return value ? value.replace('T', ' ').slice(0, 16) : '-'
}
function timeRange(lesson: any) {
  const start = String(lesson.start_at).slice(11, 16)
  const [hour, minute] = start.split(':').map(Number)
  const endTotal = hour * 60 + minute + (lesson.duration_minutes ?? 60)
  const end = `${pad(Math.floor(endTotal / 60))}:${pad(endTotal % 60)}`
  return `${start} - ${end}`
}
const statusClass = (status: string) => ({
  SCHEDULED: 'is-scheduled', DONE: 'is-done', CANCELLED: 'is-cancelled',
}[status] || '')

const calendarWeeks = computed(() => {
  const names = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const grouped: Record<string, any[]> = {}
  for (const item of summary.upcoming_schedule || []) {
    const key = String(item.start_at).slice(0, 10)
    ;(grouped[key] ||= []).push(item)
  }
  const weeks: any[] = []
  for (let w = 0; w < 2; w++) {
    const days = []
    for (let d = 0; d < 7; d++) {
      const date = new Date(today)
      date.setDate(today.getDate() + w * 7 + d)
      const key = formatDate(date)
      days.push({
        key,
        weekday: names[date.getDay()],
        label: `${date.getMonth() + 1}/${date.getDate()}`,
        isToday: w === 0 && d === 0,
        items: grouped[key] || [],
      })
    }
    const first = days[0]
    const last = days[days.length - 1]
    weeks.push({ caption: `${first.label} ~ ${last.label}`, days })
  }
  return weeks
})

async function load() {
  loading.value = true
  try {
    const { data } = await api.dashboard.summary()
    Object.assign(summary, data)
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await load()
  if (!auth.user?.default_venue_id) {
    venueVisible.value = true
  }
})
</script>

<style scoped>
.stat { text-align: center; padding: 8px 0; }
.stat .num { font-size: 30px; font-weight: 700; }
.stat .lbl { color: #888; font-size: 13px; margin-top: 4px; }
.card-head { display: flex; justify-content: space-between; align-items: center; }
.calendar { display: grid; gap: 18px; }
.week-caption { font-size: 12px; color: #909399; margin-bottom: 6px; }
.week-grid { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; }
.day-col { border: 1px solid #ebeef5; border-radius: 8px; overflow: hidden; background: #fff; }
.day-col.today { border-color: #409eff; box-shadow: 0 0 0 1px #409eff inset; }
.day-head { display: flex; justify-content: space-between; align-items: center; padding: 6px 8px; background: #f5f7fa; font-size: 12px; color: #303133; }
.day-col.today .day-head { background: #ecf5ff; color: #409eff; font-weight: 600; }
.day-head small { color: #909399; font-weight: 400; }
.day-body { padding: 6px; min-height: 96px; display: flex; flex-direction: column; gap: 5px; }
.lesson { border-left: 3px solid #409eff; background: #ecf5ff; border-radius: 4px; padding: 4px 6px; font-size: 11px; }
.lesson.is-done { border-left-color: #67c23a; background: #f0f9eb; }
.lesson.is-cancelled { border-left-color: #c0c4cc; background: #f4f4f5; color: #909399; text-decoration: line-through; }
.lesson-time { font-weight: 600; color: #409eff; }
.lesson-title { margin: 1px 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lesson-meta { display: flex; justify-content: space-between; gap: 4px; color: #606266; }
.no-lesson { color: #c0c4cc; font-size: 12px; text-align: center; padding: 12px 0; }
</style>
