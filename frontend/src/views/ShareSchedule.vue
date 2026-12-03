<template>
  <div class="share-page">
    <div class="share-card">
      <header class="share-head">
        <div>
          <h1>课表</h1>
          <p v-if="data">{{ data.venue_name || '全部场馆' }} · {{ data.coach_name }} 教练</p>
        </div>
        <div class="week-nav">
          <el-button :icon="ArrowLeft" circle size="small" @click="changeWeek(-7)" />
          <span>{{ weekLabel }}</span>
          <el-button :icon="ArrowRight" circle size="small" @click="changeWeek(7)" />
        </div>
      </header>

      <el-alert v-if="error" type="error" :closable="false" show-icon :title="error" />
      <el-skeleton v-else-if="loading" :rows="6" animated />
      <el-empty v-else-if="!grouped.length" description="本周暂无课程" />
      <div v-else class="days">
        <section v-for="day in grouped" :key="day.key" class="day">
          <h2>{{ day.label }}</h2>
          <div class="lesson" v-for="item in day.items" :key="item.start_at + item.title">
            <span class="time">{{ timeOf(item.start_at) }}</span>
            <span class="title">{{ item.title }}</span>
            <span v-if="item.stroke" class="stroke">{{ strokeLabel(item.stroke) }}</span>
            <span v-if="item.student_name" class="student">{{ item.student_name }}</span>
            <el-tag v-if="item.status === 'DONE'" type="success" size="small">已完成</el-tag>
          </div>
        </section>
      </div>
      <footer class="share-foot">此页面为只读分享，仅显示课程时段，不包含联系方式。</footer>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, ArrowRight } from '@element-plus/icons-vue'
import { api } from '../api/client'

const route = useRoute()
const token = String(route.params.token || '')
const data = ref<any>(null)
const loading = ref(false)
const error = ref('')
const weekStart = ref(startOfWeek(new Date()))

function pad(value: number) { return String(value).padStart(2, '0') }
function formatDate(date: Date) {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}
function startOfWeek(date: Date) {
  const result = new Date(date)
  result.setDate(result.getDate() - ((result.getDay() + 6) % 7))
  result.setHours(0, 0, 0, 0)
  return result
}
function addDays(date: Date, days: number) {
  const result = new Date(date)
  result.setDate(result.getDate() + days)
  return result
}

const weekLabel = computed(() => {
  const end = addDays(weekStart.value, 6)
  return `${formatDate(weekStart.value)} ~ ${formatDate(end)}`
})
const grouped = computed(() => {
  if (!data.value?.lessons?.length) return []
  const names = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
  const map: Record<string, any[]> = {}
  for (const item of data.value.lessons) {
    const key = item.start_at.slice(0, 10)
    ;(map[key] ||= []).push(item)
  }
  return Object.keys(map).sort().map(key => {
    const date = new Date(`${key}T00:00:00`)
    return { key, label: `${names[(date.getDay() + 6) % 7]} ${date.getMonth() + 1}/${date.getDate()}`, items: map[key] }
  })
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const { data: payload } = await api.publicSchedule(token, {
      from: formatDate(weekStart.value),
      to: formatDate(addDays(weekStart.value, 7)),
    })
    data.value = payload
  } catch (err: any) {
    if (err?.response?.status === 410) error.value = '该分享链接已失效，请联系教练重新获取。'
    else error.value = '课表加载失败，请稍后再试。'
  } finally {
    loading.value = false
  }
}

function changeWeek(days: number) {
  weekStart.value = addDays(weekStart.value, days)
  load()
}
const timeOf = (value: string) => value.slice(11, 16)
const strokes: Record<string, string> = {
  FREESTYLE: '自由泳', BREASTSTROKE: '蛙泳', BACKSTROKE: '仰泳', BUTTERFLY: '蝶泳', MIXED: '混合',
}
const strokeLabel = (value: string) => strokes[value] || value

onMounted(load)
</script>

<style scoped>
.share-page { min-height: 100vh; padding: 24px 12px; background: linear-gradient(160deg, #eef6ff, #f7fbff 55%, #ffffff); }
.share-card { max-width: 880px; margin: 0 auto; background: #fff; border-radius: 12px; padding: 24px; box-shadow: 0 8px 30px rgba(31, 78, 121, 0.08); }
.share-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; border-bottom: 1px solid #ebeef5; padding-bottom: 14px; margin-bottom: 16px; }
.share-head h1 { margin: 0 0 4px; font-size: 22px; }
.share-head p { margin: 0; color: #606266; font-size: 14px; }
.week-nav { display: flex; align-items: center; gap: 8px; font-size: 13px; color: #606266; white-space: nowrap; }
.days { display: grid; gap: 14px; }
.day h2 { margin: 0 0 8px; font-size: 15px; color: #303133; }
.lesson { display: flex; align-items: center; gap: 12px; padding: 8px 12px; border-radius: 6px; background: #f5f9ff; margin-bottom: 6px; }
.time { font-weight: 600; color: #409eff; }
.title { flex: 1; }
.stroke { color: #7a5af8; font-size: 13px; }
.student { color: #606266; font-size: 13px; }
.share-foot { margin-top: 20px; color: #909399; font-size: 12px; text-align: center; }
</style>
