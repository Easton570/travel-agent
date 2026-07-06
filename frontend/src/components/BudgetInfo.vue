<script setup lang="ts">
import type { Budget } from '@/types'

defineProps<{
  budget: Budget
}>()
</script>

<template>
  <a-card title="💰 预算明细" class="budget-info-card">
    <a-row :gutter="16">
      <a-col :xs="12" :sm="12" :md="6">
        <a-statistic title="景点门票" :value="budget.total_attractions ?? 0" suffix="元" />
      </a-col>
      <a-col :xs="12" :sm="12" :md="6">
        <a-statistic title="酒店住宿" :value="budget.total_hotels ?? 0" suffix="元" />
      </a-col>
      <a-col :xs="12" :sm="12" :md="6">
        <a-statistic title="餐饮费用" :value="budget.total_meals ?? 0" suffix="元" />
      </a-col>
      <a-col :xs="12" :sm="12" :md="6">
        <a-statistic title="交通费用" :value="budget.total_transportation ?? 0" suffix="元" />
      </a-col>
    </a-row>
    <a-divider />
    <a-row>
      <a-col :span="24" style="text-align: center">
        <a-statistic
          title="预估总费用"
          :value="budget.total ?? 0"
          suffix="元"
          :value-style="{ color: '#cf1322', fontSize: '32px', fontWeight: 'bold' }"
        />
      </a-col>
    </a-row>
  </a-card>
</template>

<style scoped>
.budget-info-card {
  border-radius: 16px;
  border: none;
  box-shadow: 0 4px 24px rgba(15, 23, 42, 0.06);
}
</style>
