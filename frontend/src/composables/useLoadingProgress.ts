import { ref } from 'vue'

export function useLoadingProgress() {
  const loading = ref(false)
  const loadingProgress = ref(0)
  const loadingStatus = ref('')

  let progressInterval: ReturnType<typeof setInterval> | null = null

  const startProgress = () => {
    loading.value = true
    loadingProgress.value = 0
    loadingStatus.value = ''

    progressInterval = setInterval(() => {
      if (loadingProgress.value < 90) {
        loadingProgress.value += 10
        if (loadingProgress.value <= 30) loadingStatus.value = '🔍 正在搜索景点...'
        else if (loadingProgress.value <= 50) loadingStatus.value = '🌤️ 正在查询天气...'
        else if (loadingProgress.value <= 70) loadingStatus.value = '🏨 正在推荐酒店...'
        else loadingStatus.value = '📋 正在生成行程计划...'
      }
    }, 500)
  }

  const completeProgress = () => {
    if (progressInterval) clearInterval(progressInterval)
    progressInterval = null
    loadingProgress.value = 100
    loadingStatus.value = '✅ 完成！'
  }

  const failProgress = () => {
    if (progressInterval) clearInterval(progressInterval)
    progressInterval = null
  }

  const resetProgress = () => {
    loading.value = false
  }

  return {
    loading,
    loadingProgress,
    loadingStatus,
    startProgress,
    completeProgress,
    failProgress,
    resetProgress,
  }
}
