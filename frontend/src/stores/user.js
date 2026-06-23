import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useUserStore = defineStore('user', () => {
  const currentUser = ref({ id: 'USER-001', name: '张法务', role: '法务' })

  const availableUsers = [
    { id: 'USER-001', name: '张法务', role: '法务' },
    { id: 'USER-002', name: '李采购', role: '采购' },
    { id: 'USER-003', name: '王财务', role: '财务' },
    { id: 'USER-004', name: '陈管理', role: '管理员' },
  ]

  // 中文角色名 → 英文字段键
  const roleMap = { '法务': 'legal', '采购': 'procurement', '财务': 'finance' }

  const currentRoleKey = computed(() => roleMap[currentUser.value.role] || 'legal')

  function switchUser(user) {
    currentUser.value = user
  }

  return { currentUser, availableUsers, currentRoleKey, switchUser }
})
