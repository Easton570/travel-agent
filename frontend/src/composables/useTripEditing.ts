import { ref, type Ref } from 'vue'
import { message } from 'ant-design-vue'
import type { Attraction, TripPlan } from '@/types'

export function useTripEditing(
  tripPlan: Ref<TripPlan | null>,
  options?: {
    onSave?: () => void | Promise<void>
  },
) {
  const editMode = ref(false)
  const originalPlan = ref<TripPlan | null>(null)

  const toggleEditMode = () => {
    if (!tripPlan.value) return
    editMode.value = true
    originalPlan.value = JSON.parse(JSON.stringify(tripPlan.value)) as TripPlan
  }

  const moveAttraction = (
    dayIndex: number,
    attractionIndex: number,
    direction: 'up' | 'down',
  ) => {
    if (!tripPlan.value) return
    const attractions = tripPlan.value.days[dayIndex].attractions
    const newIndex = direction === 'up' ? attractionIndex - 1 : attractionIndex + 1

    if (newIndex >= 0 && newIndex < attractions.length) {
      ;[attractions[attractionIndex], attractions[newIndex]] = [
        attractions[newIndex],
        attractions[attractionIndex],
      ]
    }
  }

  const deleteAttraction = (dayIndex: number, attractionIndex: number) => {
    if (!tripPlan.value) return
    tripPlan.value.days[dayIndex].attractions.splice(attractionIndex, 1)
  }

  const addAttraction = (dayIndex: number) => {
    if (!tripPlan.value) return
    const newAttraction: Attraction = {
      name: '新景点',
      address: '',
      location: { longitude: 0, latitude: 0 },
      visit_duration: 60,
      description: '',
      category: '景点',
      ticket_price: 0,
    }
    tripPlan.value.days[dayIndex].attractions.push(newAttraction)
  }

  const saveChanges = async () => {
    if (!tripPlan.value) return
    editMode.value = false
    originalPlan.value = null
    sessionStorage.setItem('tripPlan', JSON.stringify(tripPlan.value))
    message.success('修改已保存')
    await options?.onSave?.()
  }

  const cancelEdit = () => {
    if (originalPlan.value) {
      tripPlan.value = JSON.parse(JSON.stringify(originalPlan.value)) as TripPlan
    }
    editMode.value = false
    originalPlan.value = null
  }

  return {
    editMode,
    originalPlan,
    toggleEditMode,
    moveAttraction,
    deleteAttraction,
    addAttraction,
    saveChanges,
    cancelEdit,
  }
}
