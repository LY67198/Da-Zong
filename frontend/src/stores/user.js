import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useUserStore = defineStore('user', () => {
  const currentUser = ref({ id: 'USER-001', name: '张法务', role: '法务' })

  const availableUsers = [
    { id: 'USER-001', name: '张法务', role: '法务' },
    { id: 'USER-002', name: '李采购', role: '采购' },
    { id: 'USER-003', name: '王财务', role: '财务' },
    { id: 'USER-004', name: '陈管理', role: '管理员' },
  ]

  function switchUser(user) {
    currentUser.value = user
  }

  return { currentUser, availableUsers, switchUser }
})
