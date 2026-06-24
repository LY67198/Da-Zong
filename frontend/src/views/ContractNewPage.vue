<template>
  <div>
    <div class="mb-6">
      <router-link to="/contracts" class="text-[14px] text-accent-link hover:underline flex items-center gap-1">
        <PhCaretLeft :size="14" /> 返回合同列表
      </router-link>
    </div>
    <h2 class="text-[24px] font-semibold text-text-primary mb-8">新建合同</h2>

    <div class="max-w-[560px]">
      <form @submit.prevent="handleSubmit" class="space-y-5">
        <!-- 标题 -->
        <div>
          <label class="block text-[14px] font-medium text-text-primary mb-2">合同名称</label>
          <input
            v-model="form.title"
            required
            placeholder="输入合同名称"
            class="w-full px-4 py-2.5 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-2 focus:ring-accent/40"
          />
        </div>

        <!-- 商品品类 -->
        <div>
          <label class="block text-[14px] font-medium text-text-primary mb-2">商品品类</label>
          <select
            v-model="form.commodity_type"
            required
            class="w-full px-4 py-2.5 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary focus:outline-none focus:ring-2 focus:ring-accent/40"
          >
            <option value="">选择品类</option>
            <option value="煤炭">煤炭</option>
            <option value="钢材">钢材</option>
            <option value="有色金属">有色金属</option>
            <option value="化工品">化工品</option>
            <option value="其他">其他</option>
          </select>
        </div>

        <!-- 合同类型 -->
        <div>
          <label class="block text-[14px] font-medium text-text-primary mb-2">合同类型</label>
          <select
            v-model="form.contract_type"
            required
            class="w-full px-4 py-2.5 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary focus:outline-none focus:ring-2 focus:ring-accent/40"
          >
            <option value="">选择类型</option>
            <option value="采购合同">采购合同</option>
            <option value="销售合同">销售合同</option>
            <option value="仓储合同">仓储合同</option>
            <option value="运输合同">运输合同</option>
            <option value="其他">其他</option>
          </select>
        </div>

        <!-- 相对方 -->
        <div>
          <label class="block text-[14px] font-medium text-text-primary mb-2">合同相对方</label>
          <input
            v-model="form.counterparty"
            required
            placeholder="输入相对方名称"
            class="w-full px-4 py-2.5 text-[14px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-2 focus:ring-accent/40"
          />
        </div>

        <div class="flex items-center gap-3 pt-2">
          <button
            type="submit"
            :disabled="submitting || !isAdmin"
            :title="!isAdmin ? '仅管理员可操作' : ''"
            class="px-6 py-2.5 text-[14px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors disabled:opacity-50"
          >
            {{ submitting ? '创建中...' : '创建合同' }}
          </button>
          <router-link to="/contracts" class="px-6 py-2.5 text-[14px] text-text-secondary rounded-btn hover:bg-black/5 transition-colors">
            取消
          </router-link>
        </div>
      </form>
    </div>

    <Toast :message="toastMsg" :type="toastType" :show="toastShow" @close="toastShow = false" />
  </div>
</template>

<script setup>
import { reactive, ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useContractsStore } from '../stores/contracts'
import { useUserStore } from '../stores/user'
import Toast from '../components/Toast.vue'
import { PhCaretLeft } from '@phosphor-icons/vue'

const router = useRouter()
const store = useContractsStore()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.currentUser.role === '管理员')

const form = reactive({
  title: '',
  commodity_type: '',
  contract_type: '',
  counterparty: '',
})

const submitting = ref(false)
const toastMsg = ref('')
const toastType = ref('info')
const toastShow = ref(false)

async function handleSubmit() {
  submitting.value = true
  try {
    const c = await store.create({
      title: form.title,
      commodity_type: form.commodity_type,
      contract_type: form.contract_type,
      counterparty: form.counterparty,
    })
    router.push(`/contracts/${c.id}`)
  } catch (e) {
    toastMsg.value = e.message || '创建失败'
    toastType.value = 'error'
    toastShow.value = true
  } finally {
    submitting.value = false
  }
}
</script>
