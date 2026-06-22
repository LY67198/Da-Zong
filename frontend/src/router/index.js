import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    redirect: '/contracts',
  },
  {
    path: '/contracts',
    name: 'ContractList',
    component: () => import('../views/ContractListPage.vue'),
  },
  {
    path: '/contracts/new',
    name: 'ContractNew',
    component: () => import('../views/ContractNewPage.vue'),
  },
  {
    path: '/contracts/:id',
    name: 'ContractDetail',
    component: () => import('../views/ContractDetailPage.vue'),
  },
  {
    path: '/knowledge',
    name: 'Knowledge',
    component: () => import('../views/KnowledgePage.vue'),
  },
  {
    path: '/reports',
    name: 'Reports',
    component: () => import('../views/ReportsPage.vue'),
  },
  {
    path: '/audit-logs',
    name: 'AuditLogs',
    component: () => import('../views/AuditLogPage.vue'),
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'NotFound',
    component: () => import('../views/NotFoundPage.vue'),
  },
]

export default createRouter({
  history: createWebHistory(),
  routes,
})
