<script setup lang="ts">
defineProps<{
  loading: boolean
  progress: number
  status: string
}>()
</script>

<template>
  <div v-if="loading" class="loading-progress">
    <a-progress :percent="progress" status="active" :stroke-width="10" />
    <p class="loading-status">{{ status }}</p>
  </div>
</template>

<style scoped>
.loading-progress {
  margin-top: 8px;
}

.loading-status {
  margin: 12px 0 0;
  text-align: center;
  color: #475569;
  font-size: 0.9375rem;
}
</style>
