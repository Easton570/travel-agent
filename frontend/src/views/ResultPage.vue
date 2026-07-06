<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AMapLoader from '@amap/amap-jsapi-loader'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'
import BudgetInfo from '@/components/BudgetInfo.vue'
import { useTripEditing } from '@/composables/useTripEditing'
import type { DayPlan, TripPlan } from '@/types'

const router = useRouter()
const tripPlan = ref<TripPlan | null>(null)
const activeDay = ref(0)
const mapReady = ref(false)
const mapError = ref('')

// eslint-disable-next-line @typescript-eslint/no-explicit-any
let map: any = null

const DAY_COLORS = ['#2563eb', '#059669', '#d97706', '#db2777', '#7c3aed', '#0891b2']

const hasPlan = computed(() => tripPlan.value !== null)

const totalAttractions = computed(() =>
  tripPlan.value?.days.reduce((sum, day) => sum + day.attractions.length, 0) ?? 0,
)

const totalMeals = computed(() =>
  tripPlan.value?.days.reduce((sum, day) => sum + day.meals.length, 0) ?? 0,
)

const budgetTotal = computed(() => tripPlan.value?.budget?.total ?? 0)

const {
  editMode,
  toggleEditMode,
  moveAttraction,
  deleteAttraction,
  addAttraction,
  saveChanges,
  cancelEdit,
} = useTripEditing(tripPlan, {
  onSave: async () => {
    await refreshMap()
  },
})

const overviewHighlights = computed(() => {
  if (!tripPlan.value) return []
  return [
    { label: '行程天数', value: `${tripPlan.value.days.length} 天` },
    { label: '景点数量', value: `${totalAttractions.value} 个` },
    { label: '餐饮安排', value: `${totalMeals.value} 餐` },
    { label: '预估总预算', value: budgetTotal.value ? `¥${budgetTotal.value}` : '待定' },
  ]
})

const selectedDay = computed<DayPlan | null>(() => tripPlan.value?.days[activeDay.value] ?? null)

const mealLabel = (type: string) => {
  const map: Record<string, string> = {
    breakfast: '早餐',
    lunch: '午餐',
    dinner: '晚餐',
    snack: '小吃',
  }
  return map[type] ?? type
}

onMounted(async () => {
  const raw = sessionStorage.getItem('tripPlan')
  if (raw) {
    try {
      tripPlan.value = JSON.parse(raw) as TripPlan
    } catch {
      tripPlan.value = null
    }
  }
  if (!tripPlan.value) return
  await nextTick()
  await initMap()
})

const goHome = () => router.push({ name: 'home' })

const scrollToSection = (id: string) => {
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

const destroyMap = () => {
  if (map) {
    map.destroy()
    map = null
  }
  mapReady.value = false
}

const refreshMap = async () => {
  destroyMap()
  mapError.value = ''
  await nextTick()
  await initMap()
}

const initMap = async () => {
  if (!tripPlan.value) return

  const amapKey = import.meta.env.VITE_AMAP_WEB_KEY
  const securityCode = import.meta.env.VITE_AMAP_SECURITY_CODE
  if (!amapKey || amapKey === 'your_amap_web_key') {
    mapError.value = '请配置 VITE_AMAP_WEB_KEY（frontend/.env）并重启 npm run dev'
    return
  }

  try {
    if (securityCode && securityCode !== 'your_amap_security_code') {
      ;(window as unknown as { _AMapSecurityConfig?: { securityJsCode: string } })._AMapSecurityConfig = {
        securityJsCode: securityCode,
      }
    }

    const AMap = await AMapLoader.load({ key: amapKey, version: '2.0' })

    const first = tripPlan.value.days[0]?.attractions[0]
    const center = first
      ? [first.location.longitude, first.location.latitude]
      : [116.397128, 39.916527]

    map = new AMap.Map('amap-container', {
      zoom: 12,
      center,
      mapStyle: 'amap://styles/whitesmoke',
    })

    const bounds: number[][] = []

    tripPlan.value.days.forEach((day, dayIdx) => {
      const color = DAY_COLORS[dayIdx % DAY_COLORS.length]
      day.attractions.forEach((attraction, index) => {
        const lng = attraction.location.longitude
        const lat = attraction.location.latitude
        bounds.push([lng, lat])

        const marker = new AMap.Marker({
          position: [lng, lat],
          title: attraction.name,
          label: {
            content: `<span style="background:${color};color:#fff;padding:2px 6px;border-radius:10px;font-size:12px;">D${dayIdx + 1}-${index + 1}</span>`,
            direction: 'top',
          },
        })
        map.add(marker)
      })
    })

    if (bounds.length > 1) {
      map.setFitView(undefined, false, [60, 60, 60, 60])
    }

    mapReady.value = true
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err)
    mapError.value = `地图加载失败: ${message}。请检查 Web端 Key、安全密钥及域名白名单(localhost)。`
  }
}

const exportAsImage = async () => {
  const element = document.getElementById('trip-plan-content')
  if (!element || !tripPlan.value) return
  const canvas = await html2canvas(element, { scale: 2, useCORS: true })
  const link = document.createElement('a')
  link.download = `${tripPlan.value.city}旅行计划.png`
  link.href = canvas.toDataURL()
  link.click()
}

const exportAsPDF = async () => {
  const element = document.getElementById('trip-plan-content')
  if (!element || !tripPlan.value) return
  const canvas = await html2canvas(element, { scale: 2, useCORS: true })
  const imgData = canvas.toDataURL('image/png')
  const pdf = new jsPDF('p', 'mm', 'a4')
  const imgWidth = 210
  const imgHeight = (canvas.height * imgWidth) / canvas.width
  pdf.addImage(imgData, 'PNG', 0, 0, imgWidth, imgHeight)
  pdf.save(`${tripPlan.value.city}旅行计划.pdf`)
}
</script>

<template>
  <div class="result-page">
    <!-- Empty state -->
    <div v-if="!hasPlan" class="result-empty">
      <div class="empty-icon">🗺️</div>
      <h1>暂无旅行计划</h1>
      <p>请先在首页填写需求，生成专属行程</p>
      <a-button type="primary" size="large" @click="goHome">开始规划</a-button>
    </div>

    <template v-else>
      <!-- Hero -->
      <header class="result-hero">
        <div class="hero-bg" />
        <div class="hero-content">
          <p class="hero-eyebrow">YOUR TRIP PLAN</p>
          <h1 class="hero-title">{{ tripPlan!.city }}</h1>
          <p class="hero-dates">{{ tripPlan!.start_date }} → {{ tripPlan!.end_date }}</p>
          <p class="hero-suggestion">{{ tripPlan!.overall_suggestions }}</p>

          <div class="hero-stats">
            <div v-for="item in overviewHighlights" :key="item.label" class="hero-stat">
              <span class="hero-stat-value">{{ item.value }}</span>
              <span class="hero-stat-label">{{ item.label }}</span>
            </div>
          </div>

          <div class="hero-actions">
            <a-button size="large" @click="goHome">重新规划</a-button>
            <a-button v-if="!editMode" size="large" @click="toggleEditMode">编辑行程</a-button>
            <template v-else>
              <a-button type="primary" size="large" @click="saveChanges">保存修改</a-button>
              <a-button size="large" @click="cancelEdit">取消编辑</a-button>
            </template>
            <a-button type="primary" size="large" @click="exportAsImage">导出图片</a-button>
            <a-button size="large" @click="exportAsPDF">导出 PDF</a-button>
          </div>
        </div>
      </header>

      <!-- Section nav -->
      <nav class="section-nav">
        <button type="button" @click="scrollToSection('section-overview')">行程概览</button>
        <button type="button" @click="scrollToSection('section-budget')">预算明细</button>
        <button type="button" @click="scrollToSection('section-map')">地图可视化</button>
        <button type="button" @click="scrollToSection('section-daily')">每日行程</button>
        <button type="button" @click="scrollToSection('section-weather')">天气信息</button>
      </nav>

      <div id="trip-plan-content" class="result-body">
        <!-- 1. Itinerary overview -->
        <section id="section-overview" class="result-section">
          <div class="section-head">
            <span class="section-index">01</span>
            <div>
              <h2>行程概览</h2>
              <p>整体安排与关键数据一览</p>
            </div>
          </div>

          <div class="overview-grid">
            <a-card class="overview-card overview-card--primary">
              <h3>总体建议</h3>
              <p>{{ tripPlan!.overall_suggestions }}</p>
            </a-card>

            <a-card class="overview-card">
              <h3>行程摘要</h3>
              <ul class="overview-list">
                <li v-for="day in tripPlan!.days" :key="day.date">
                  <strong>Day {{ day.day_index + 1 }}</strong>
                  <span>{{ day.date }}</span>
                  <span>{{ day.attractions.length }} 个景点 · {{ day.meals.length }} 餐</span>
                </li>
              </ul>
            </a-card>

            <a-card class="overview-card">
              <h3>每日主题</h3>
              <ul class="overview-list">
                <li v-for="day in tripPlan!.days" :key="`desc-${day.date}`">
                  <strong>Day {{ day.day_index + 1 }}</strong>
                  <span>{{ day.description }}</span>
                </li>
              </ul>
            </a-card>
          </div>
        </section>

        <!-- 2. Budget breakdown -->
        <section id="section-budget" class="result-section">
          <div class="section-head">
            <span class="section-index">02</span>
            <div>
              <h2>预算明细</h2>
              <p>费用构成与预估总支出</p>
            </div>
          </div>

          <BudgetInfo v-if="tripPlan!.budget" :budget="tripPlan!.budget" />

          <a-card v-else class="budget-card budget-card--empty">
            <p>暂无预算数据</p>
          </a-card>
        </section>

        <!-- 3. Map visualization -->
        <section id="section-map" class="result-section">
          <div class="section-head">
            <span class="section-index">03</span>
            <div>
              <h2>地图可视化</h2>
              <p>景点位置与每日路线标记</p>
            </div>
          </div>

          <a-card class="map-card">
            <div class="map-legend">
              <span
                v-for="(day, idx) in tripPlan!.days"
                :key="`map-day-${day.date}`"
                class="map-legend-item"
              >
                <i :style="{ background: DAY_COLORS[idx % DAY_COLORS.length] }" />
                Day {{ day.day_index + 1 }} · {{ day.attractions.length }} 站
              </span>
            </div>

            <div v-if="mapError" class="map-placeholder">{{ mapError }}</div>
            <div id="amap-container" class="map-container" :class="{ 'map-container--ready': mapReady }" />
          </a-card>
        </section>

        <!-- 4. Daily itinerary details -->
        <section id="section-daily" class="result-section">
          <div class="section-head">
            <span class="section-index">04</span>
            <div>
              <h2>每日行程详情</h2>
              <p>景点、餐饮、住宿与交通安排</p>
            </div>
          </div>

          <div class="daily-toolbar">
            <a-tag v-if="editMode" color="orange">编辑模式</a-tag>
            <a-button v-if="!editMode" type="primary" ghost @click="toggleEditMode">编辑行程</a-button>
            <template v-else>
              <a-button type="primary" @click="saveChanges">保存</a-button>
              <a-button @click="cancelEdit">取消</a-button>
              <a-button @click="addAttraction(activeDay)">添加景点</a-button>
            </template>
          </div>

          <a-tabs v-model:active-key="activeDay" class="day-tabs">
            <a-tab-pane
              v-for="day in tripPlan!.days"
              :key="day.day_index"
              :tab="`Day ${day.day_index + 1} · ${day.date}`"
            >
              <div v-if="selectedDay" class="day-detail">
                <div class="day-meta">
                  <a-tag color="blue">{{ selectedDay.transportation }}</a-tag>
                  <a-tag color="green">{{ selectedDay.accommodation }}</a-tag>
                </div>
                <p class="day-description">{{ selectedDay.description }}</p>

                <div v-if="selectedDay.hotel" class="hotel-block">
                  <h4>🏨 住宿推荐</h4>
                  <p><strong>{{ selectedDay.hotel.name }}</strong></p>
                  <p>{{ selectedDay.hotel.address }}</p>
                  <p>
                    {{ selectedDay.hotel.price_range }}
                    <span v-if="selectedDay.hotel.estimated_cost"> · ¥{{ selectedDay.hotel.estimated_cost }}/晚</span>
                  </p>
                </div>

                <h4 class="sub-heading">📍 景点安排</h4>
                <div class="attraction-grid">
                  <article
                    v-for="(attraction, idx) in selectedDay.attractions"
                    :key="`${attraction.name}-${idx}`"
                    class="attraction-card"
                  >
                    <div class="attraction-image-wrap">
                      <img
                        v-if="attraction.image_url"
                        :src="attraction.image_url"
                        :alt="attraction.name"
                        loading="lazy"
                      />
                      <div v-else class="attraction-image-fallback">🏛️</div>
                      <span class="attraction-badge">第 {{ idx + 1 }} 站</span>
                    </div>
                    <div class="attraction-body">
                      <a-input
                        v-if="editMode"
                        v-model:value="attraction.name"
                        placeholder="景点名称"
                        class="edit-input"
                      />
                      <h5 v-else>{{ attraction.name }}</h5>
                      <a-textarea
                        v-if="editMode"
                        v-model:value="attraction.description"
                        placeholder="景点描述"
                        :rows="2"
                        class="edit-input"
                      />
                      <p v-else class="attraction-desc">{{ attraction.description }}</p>
                      <div class="attraction-meta">
                        <span>⏱ {{ attraction.visit_duration }} 分钟</span>
                        <span>🎫 ¥{{ attraction.ticket_price ?? 0 }}</span>
                        <span v-if="attraction.rating">⭐ {{ attraction.rating }}</span>
                      </div>
                      <p class="attraction-address">{{ attraction.address }}</p>
                      <div v-if="editMode" class="edit-buttons">
                        <a-button size="small" @click="moveAttraction(day.day_index, idx, 'up')">上移</a-button>
                        <a-button size="small" @click="moveAttraction(day.day_index, idx, 'down')">下移</a-button>
                        <a-button size="small" danger @click="deleteAttraction(day.day_index, idx)">删除</a-button>
                      </div>
                    </div>
                  </article>
                </div>

                <h4 class="sub-heading">🍽️ 餐饮安排</h4>
                <div class="meal-list">
                  <div v-for="meal in selectedDay.meals" :key="`${meal.type}-${meal.name}`" class="meal-item">
                    <span class="meal-type">{{ mealLabel(meal.type) }}</span>
                    <div>
                      <strong>{{ meal.name }}</strong>
                      <p v-if="meal.description">{{ meal.description }}</p>
                      <span class="meal-cost">¥{{ meal.estimated_cost ?? 0 }}</span>
                    </div>
                  </div>
                </div>
              </div>
            </a-tab-pane>
          </a-tabs>
        </section>

        <!-- 5. Weather information -->
        <section id="section-weather" class="result-section">
          <div class="section-head">
            <span class="section-index">05</span>
            <div>
              <h2>天气信息</h2>
              <p>每日天气预报，助力出行决策</p>
            </div>
          </div>

          <div v-if="tripPlan!.weather_info.length" class="weather-grid">
            <a-card
              v-for="weather in tripPlan!.weather_info"
              :key="weather.date"
              class="weather-card"
            >
              <p class="weather-date">{{ weather.date }}</p>
              <div class="weather-temps">
                <div class="weather-temp weather-temp--day">
                  <span>白天</span>
                  <strong>{{ weather.day_temp }}°C</strong>
                  <em>{{ weather.day_weather }}</em>
                </div>
                <div class="weather-temp weather-temp--night">
                  <span>夜间</span>
                  <strong>{{ weather.night_temp }}°C</strong>
                  <em>{{ weather.night_weather }}</em>
                </div>
              </div>
              <div class="weather-wind">
                {{ weather.wind_direction }} · {{ weather.wind_power }}
              </div>
            </a-card>
          </div>

          <a-card v-else class="weather-card weather-card--empty">
            <p>暂无天气数据</p>
          </a-card>
        </section>
      </div>
    </template>
  </div>
</template>

<style scoped>
.result-page {
  min-height: 100vh;
  background: #f0f4fa;
}

.result-empty {
  max-width: 480px;
  margin: 80px auto;
  text-align: center;
  padding: 48px 24px;
}

.empty-icon {
  font-size: 4rem;
  margin-bottom: 16px;
}

/* Hero */
.result-hero {
  position: relative;
  overflow: hidden;
  padding: 48px 24px 56px;
  color: #fff;
}

.hero-bg {
  position: absolute;
  inset: 0;
  background: linear-gradient(135deg, #1e3a8a 0%, #2563eb 45%, #0ea5e9 100%);
}

.hero-bg::after {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 80% 20%, rgba(255, 255, 255, 0.15), transparent 40%);
}

.hero-content {
  position: relative;
  max-width: 1100px;
  margin: 0 auto;
}

.hero-eyebrow {
  letter-spacing: 0.2em;
  font-size: 0.75rem;
  opacity: 0.85;
  margin: 0 0 8px;
}

.hero-title {
  margin: 0;
  font-size: clamp(2.5rem, 6vw, 3.5rem);
  font-weight: 700;
}

.hero-dates {
  margin: 8px 0 16px;
  font-size: 1.125rem;
  opacity: 0.9;
}

.hero-suggestion {
  max-width: 720px;
  margin: 0 0 28px;
  line-height: 1.7;
  opacity: 0.95;
}

.hero-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
  margin-bottom: 28px;
}

.hero-stat {
  background: rgba(255, 255, 255, 0.12);
  backdrop-filter: blur(8px);
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 14px;
  padding: 16px;
}

.hero-stat-value {
  display: block;
  font-size: 1.375rem;
  font-weight: 700;
}

.hero-stat-label {
  font-size: 0.8125rem;
  opacity: 0.85;
}

.hero-actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

/* Section nav */
.section-nav {
  position: sticky;
  top: 0;
  z-index: 100;
  display: flex;
  gap: 8px;
  overflow-x: auto;
  padding: 12px 16px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid #e2e8f0;
  max-width: 1100px;
  margin: 0 auto;
}

.section-nav button {
  flex-shrink: 0;
  border: none;
  background: #eef2ff;
  color: #3730a3;
  padding: 8px 16px;
  border-radius: 999px;
  font-size: 0.875rem;
  cursor: pointer;
  transition: background 0.2s, color 0.2s;
}

.section-nav button:hover {
  background: #2563eb;
  color: #fff;
}

/* Body sections */
.result-body {
  max-width: 1100px;
  margin: 0 auto;
  padding: 32px 16px 64px;
}

.result-section {
  margin-bottom: 48px;
  scroll-margin-top: 72px;
}

.section-head {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  margin-bottom: 20px;
}

.section-index {
  font-size: 2rem;
  font-weight: 800;
  color: #cbd5e1;
  line-height: 1;
}

.section-head h2 {
  margin: 0 0 4px;
  font-size: 1.5rem;
  color: #0f172a;
}

.section-head p {
  margin: 0;
  color: #64748b;
}

/* Overview */
.overview-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 16px;
}

.overview-card {
  border-radius: 16px;
  border: none;
  box-shadow: 0 4px 24px rgba(15, 23, 42, 0.06);
}

.overview-card--primary {
  background: linear-gradient(160deg, #eff6ff, #ffffff);
}

.overview-card h3 {
  margin: 0 0 12px;
  font-size: 1rem;
  color: #334155;
}

.overview-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.overview-list li {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px 0;
  border-bottom: 1px solid #f1f5f9;
  font-size: 0.875rem;
  color: #475569;
}

.overview-list li:last-child {
  border-bottom: none;
}

.overview-list strong {
  color: #0f172a;
}

/* Budget */
.budget-card {
  border-radius: 16px;
  border: none;
  box-shadow: 0 4px 24px rgba(15, 23, 42, 0.06);
}

.budget-total {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 24px;
  padding-bottom: 20px;
  border-bottom: 1px solid #f1f5f9;
}

.budget-total span {
  color: #64748b;
}

.budget-total strong {
  font-size: 2rem;
  color: #2563eb;
}

.budget-row {
  margin-bottom: 16px;
}

.budget-row-head {
  display: flex;
  justify-content: space-between;
  margin-bottom: 6px;
  font-size: 0.875rem;
}

.budget-track {
  height: 10px;
  background: #f1f5f9;
  border-radius: 999px;
  overflow: hidden;
}

.budget-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.6s ease;
}

.budget-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 20px;
}

.budget-legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.8125rem;
  color: #64748b;
}

.budget-legend-item i {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  display: inline-block;
}

.budget-card--empty {
  text-align: center;
  color: #94a3b8;
}

/* Map */
.map-card {
  border-radius: 16px;
  border: none;
  box-shadow: 0 4px 24px rgba(15, 23, 42, 0.06);
  overflow: hidden;
}

.map-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 12px;
}

.map-legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.8125rem;
  color: #475569;
}

.map-legend-item i {
  width: 12px;
  height: 12px;
  border-radius: 4px;
  display: inline-block;
}

.map-container {
  width: 100%;
  height: 480px;
  border-radius: 12px;
  background: #e2e8f0;
}

.map-container--ready {
  background: transparent;
}

.map-placeholder {
  height: 480px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #f8fafc;
  border-radius: 12px;
  color: #94a3b8;
  margin-bottom: 12px;
}

/* Daily */
.day-tabs :deep(.ant-tabs-nav) {
  margin-bottom: 20px;
}

.day-detail {
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

.day-meta {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.day-description {
  color: #475569;
  line-height: 1.7;
  margin-bottom: 20px;
}

.hotel-block {
  background: #f0fdf4;
  border: 1px solid #bbf7d0;
  border-radius: 12px;
  padding: 16px;
  margin-bottom: 24px;
}

.hotel-block h4 {
  margin: 0 0 8px;
}

.sub-heading {
  margin: 24px 0 16px;
  font-size: 1rem;
  color: #334155;
}

.daily-toolbar {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.edit-buttons {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 12px;
}

.edit-input {
  margin-bottom: 8px;
}

.attraction-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 16px;
}

.attraction-card {
  background: #fff;
  border-radius: 14px;
  overflow: hidden;
  border: 1px solid #e2e8f0;
  transition: box-shadow 0.2s, transform 0.2s;
}

.attraction-card:hover {
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.1);
  transform: translateY(-2px);
}

.attraction-image-wrap {
  position: relative;
  height: 180px;
  background: #f1f5f9;
}

.attraction-image-wrap img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.attraction-image-fallback {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 3rem;
}

.attraction-badge {
  position: absolute;
  top: 10px;
  left: 10px;
  background: rgba(15, 23, 42, 0.75);
  color: #fff;
  font-size: 0.75rem;
  padding: 4px 10px;
  border-radius: 999px;
}

.attraction-body {
  padding: 14px;
}

.attraction-body h5 {
  margin: 0 0 6px;
  font-size: 1rem;
}

.attraction-desc {
  margin: 0 0 10px;
  font-size: 0.8125rem;
  color: #64748b;
  line-height: 1.5;
}

.attraction-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 0.75rem;
  color: #475569;
  margin-bottom: 6px;
}

.attraction-address {
  margin: 0;
  font-size: 0.75rem;
  color: #94a3b8;
}

.meal-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.meal-item {
  display: flex;
  gap: 14px;
  padding: 14px;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
}

.meal-type {
  flex-shrink: 0;
  width: 48px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #fef3c7;
  color: #b45309;
  border-radius: 10px;
  font-size: 0.75rem;
  font-weight: 600;
}

.meal-item strong {
  display: block;
  margin-bottom: 4px;
}

.meal-item p {
  margin: 0 0 4px;
  font-size: 0.8125rem;
  color: #64748b;
}

.meal-cost {
  font-size: 0.8125rem;
  color: #059669;
  font-weight: 600;
}

/* Weather */
.weather-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 16px;
}

.weather-card {
  border-radius: 16px;
  border: none;
  box-shadow: 0 4px 24px rgba(15, 23, 42, 0.06);
  text-align: center;
}

.weather-date {
  margin: 0 0 16px;
  font-weight: 600;
  color: #334155;
}

.weather-temps {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-bottom: 12px;
}

.weather-temp {
  padding: 12px;
  border-radius: 12px;
}

.weather-temp--day {
  background: #fff7ed;
}

.weather-temp--night {
  background: #eff6ff;
}

.weather-temp span {
  display: block;
  font-size: 0.75rem;
  color: #64748b;
  margin-bottom: 4px;
}

.weather-temp strong {
  display: block;
  font-size: 1.5rem;
  color: #0f172a;
}

.weather-temp em {
  display: block;
  font-style: normal;
  font-size: 0.8125rem;
  color: #475569;
  margin-top: 4px;
}

.weather-wind {
  font-size: 0.8125rem;
  color: #94a3b8;
}

.weather-card--empty {
  text-align: center;
  color: #94a3b8;
}
</style>
