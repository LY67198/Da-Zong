<template>
  <div class="glass-panel p-4 mb-6 flex items-center gap-3 flex-wrap">
    <input
      v-model="filters.contract_id"
      placeholder="合同 ID"
      class="px-3 py-2 text-[13px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-1 focus:ring-accent/40 w-[180px]"
    />
    <select
      v-model="filters.event_type"
      class="px-3 py-2 text-[13px] rounded-input border border-black/10 bg-white/70 text-text-secondary"
    >
      <option value="">全部事件</option>
      <option value="task_created">审查任务创建</option>
      <option value="task_completed">审查任务完成</option>
      <option value="task_failed">审查任务失败</option>
      <option value="result_updated">复核结果更新</option>
      <option value="checklist_updated">清单项更新</option>
      <option value="report_generated">报告生成</option>
    </select>
    <input
      v-model="filters.actor_id"
      placeholder="操作人 ID"
      class="px-3 py-2 text-[13px] rounded-input border border-black/10 bg-white/70 text-text-primary placeholder:text-text-placeholder focus:outline-none focus:ring-1 focus:ring-accent/40 w-[150px]"
    />
    <button
      @click="$emit('search')"
      class="px-4 py-2 text-[13px] font-medium bg-accent text-white rounded-btn hover:bg-accent-hover transition-colors"
    >
      查询
    </button>
    <button
      @click="$emit('reset')"
      class="px-4 py-2 text-[13px] text-text-secondary rounded-btn hover:bg-black/5 transition-colors"
    >
      重置
    </button>
  </div>
</template>

<script setup>
defineProps({ filters: Object })
defineEmits(['search', 'reset'])
</script>
