<script setup lang="ts">
import axios from 'axios'
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import LoadingProgress from '@/components/LoadingProgress.vue'
import { useLoadingProgress } from '@/composables/useLoadingProgress'
import { generateTripPlan } from '@/services/api'
import type { TripPlanRequest } from '@/types'

const router = useRouter()
const {
  loading,
  loadingProgress,
  loadingStatus,
  startProgress,
  completeProgress,
  failProgress,
  resetProgress,
} = useLoadingProgress()

const formData = ref<TripPlanRequest>({
  city: '',
  start_date: '',
  end_date: '',
  days: 3,
  preferences: '历史文化',
  budget: '中等',
  transportation: '公共交通',
  accommodation: '经济型酒店',
})

const preferenceOptions = ['历史文化', '自然风光', '美食探店', '亲子游', '热门景点']
const budgetOptions = ['经济', '中等', '高端']
const transportOptions = ['公共交通', '自驾', '打车/网约车', '步行+地铁']
const accommodationOptions = ['经济型酒店', '舒适型', '豪华型', '民宿']

watch(
  () => [formData.value.start_date, formData.value.end_date] as const,
  ([start, end]) => {
    if (!start || !end) return
    const startMs = new Date(start).getTime()
    const endMs = new Date(end).getTime()
    if (Number.isNaN(startMs) || Number.isNaN(endMs) || endMs < startMs) return
    const diffDays = Math.floor((endMs - startMs) / (1000 * 60 * 60 * 24)) + 1
    formData.value.days = Math.max(1, diffDays)
  },
)

const handleSubmit = async () => {
  startProgress()

  try {
    const response = await generateTripPlan(formData.value)
    completeProgress()
    sessionStorage.setItem('tripPlan', JSON.stringify(response))
    router.push({ name: 'result' })
  } catch (err) {
    failProgress()
    let detail = '生成计划失败,请重试'
    if (axios.isAxiosError(err)) {
      const data = err.response?.data as { detail?: string } | undefined
      if (typeof data?.detail === 'string') detail = data.detail
      else if (err.code === 'ECONNABORTED') detail = '请求超时，请稍后重试（LLM/MCP 耗时较长）'
    }
    message.error(detail, 8)
  } finally {
    resetProgress()
  }
}
</script>

<template>
  <div class="page-shell home-container">
    <div class="page-header">
      <h1 class="page-title">✈️ 智能旅行助手</h1>
      <p class="page-subtitle">基于 AI 的个性化旅行规划</p>
    </div>

    <a-card class="form-card">
      <a-form :model="formData" layout="vertical" @finish="handleSubmit">
        <a-row :gutter="16">
          <a-col :span="24" :md="12">
            <a-form-item
              label="目的地城市"
              name="city"
              :rules="[{ required: true, message: '请输入目的地城市' }]"
            >
              <a-input v-model:value="formData.city" placeholder="如：北京" />
            </a-form-item>
          </a-col>
          <a-col :span="24" :md="12">
            <a-form-item
              label="旅行天数"
              name="days"
              :rules="[{ required: true, message: '请输入天数' }]"
            >
              <a-input-number v-model:value="formData.days" :min="1" :max="30" style="width: 100%" />
            </a-form-item>
          </a-col>
          <a-col :span="24" :md="12">
            <a-form-item
              label="开始日期"
              name="start_date"
              :rules="[{ required: true, message: '请选择开始日期' }]"
            >
              <a-input v-model:value="formData.start_date" type="date" />
            </a-form-item>
          </a-col>
          <a-col :span="24" :md="12">
            <a-form-item
              label="结束日期"
              name="end_date"
              :rules="[{ required: true, message: '请选择结束日期' }]"
            >
              <a-input v-model:value="formData.end_date" type="date" />
            </a-form-item>
          </a-col>
          <a-col :span="24" :md="12">
            <a-form-item label="旅行偏好" name="preferences">
              <a-select v-model:value="formData.preferences" :options="preferenceOptions.map(v => ({ value: v, label: v }))" />
            </a-form-item>
          </a-col>
          <a-col :span="24" :md="12">
            <a-form-item label="预算档次" name="budget">
              <a-select v-model:value="formData.budget" :options="budgetOptions.map(v => ({ value: v, label: v }))" />
            </a-form-item>
          </a-col>
          <a-col :span="24" :md="12">
            <a-form-item label="交通方式" name="transportation">
              <a-select v-model:value="formData.transportation" :options="transportOptions.map(v => ({ value: v, label: v }))" />
            </a-form-item>
          </a-col>
          <a-col :span="24" :md="12">
            <a-form-item label="住宿类型" name="accommodation">
              <a-select v-model:value="formData.accommodation" :options="accommodationOptions.map(v => ({ value: v, label: v }))" />
            </a-form-item>
          </a-col>
        </a-row>

        <a-form-item>
          <a-button type="primary" html-type="submit" size="large" block :loading="loading">
            开始规划
          </a-button>
        </a-form-item>

        <LoadingProgress
          :loading="loading"
          :progress="loadingProgress"
          :status="loadingStatus"
        />
      </a-form>
    </a-card>
  </div>
</template>
