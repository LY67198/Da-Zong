# 前端设计文档 — 大宗商品交易合同风险审查系统

版本：v0.1.0
日期：2026-06-22
状态：设计稿，待实现

## 设计解读

B2B 企业级合同审查工具，面向法务 / 采购 / 财务专业人员。
Apple 风格 — 毛玻璃面板、柔和阴影、系统感，暖灰 + 低饱和蓝。
亮色低饱和，舒适高级。

## 三要素

| 要素 | 值 | 说明 |
|---|---|---|
| DESIGN_VARIANCE | 5 | 规整中有变化，企业工具需要清晰一致 |
| MOTION_INTENSITY | 3 | 克制微动效，仅状态过渡 + hover 反馈 |
| VISUAL_DENSITY | 4 | 偏向舒适，合同文本密集需充分留白 |

## 技术栈

- **框架:** Vue 3 + Vite
- **状态管理:** Pinia
- **路由:** vue-router
- **样式:** Tailwind CSS
- **HTTP:** fetch / ky (SSE 流式用 EventSource)
- **图标:** @phosphor-icons/vue (Phosphor)

## 色彩体系 — Apple 风格 / 亮色低饱和

### 背景层

| Token | 值 | 用途 |
|---|---|---|
| `--bg-page` | `#f5f5f7` | 页面底色 |
| `--bg-card` | `rgba(255,255,255,0.72)` | 毛玻璃面板 |
| `--bg-sidebar` | `#fafafa` | 侧边栏 |

### 强调色

| Token | 值 | 用途 |
|---|---|---|
| `--accent` | `#7ba5c4` | 主强调色 |
| `--accent-hover` | `#6493b5` | 悬停态 |
| `--accent-link` | `#5a8bb5` | 文字链接 |
| `--accent-bg` | `rgba(123,165,196,0.12)` | 选中背景 |

### 文字色

| Token | 值 | 用途 |
|---|---|---|
| `--text-primary` | `#1d1d1f` | 主文字 |
| `--text-secondary` | `#6e6e73` | 次要说明 |
| `--text-placeholder` | `#aeaeb2` | 辅助/占位 |
| `--border-light` | `#d2d2d7` | 分隔线/细边框 |

### 功能色（统一低饱和）

| Token | 值 | 用途 |
|---|---|---|
| `--risk-high` | `#c97a6e` | 高风险 |
| `--risk-medium` | `#c9a96e` | 中风险 |
| `--risk-low` | `#7a9e7e` | 低风险 |
| `--success` | `#7a9e7e` | 操作成功 |
| `--info` | `#7ba5c4` | 信息提示 |

### 毛玻璃面板 CSS

```css
.glass-panel {
  background: rgba(255,255,255,0.72);
  backdrop-filter: blur(20px) saturate(180%);
  border: 1px solid rgba(0,0,0,0.06);
  border-radius: 16px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.04), 0 4px 16px rgba(0,0,0,0.04);
}
```

## 字体系统

| 用途 | 字体 |
|---|---|
| 标题/显示 | system-ui, -apple-system, PingFang SC |
| 正文 | system-ui, -apple-system |
| 数字/等宽 | SF Mono, Menlo, Consolas, monospace |

字号比例: `13 / 14 / 16 / 20 / 24 / 32px`

## 圆角系统

| 元素 | 值 |
|---|---|
| 按钮/标签 | 12px (全圆角) |
| 卡片/面板 | 16px |
| 输入框 | 10px |
| Modal | 20px |

## 边框

| 元素 | 值 |
|---|---|
| 分隔线 | `1px solid rgba(0,0,0,0.06)` |
| 卡片边框 | `1px solid rgba(0,0,0,0.06)` |
| 输入框 | `1px solid rgba(0,0,0,0.12)` |
| 聚焦环 | `2px solid rgba(123,165,196,0.4)` |

## 阴影

| 元素 | 值 |
|---|---|
| 卡片悬浮 | `0 2px 8px rgba(0,0,0,0.06)` |
| 下拉面板 | `0 4px 20px rgba(0,0,0,0.08)` |
| Modal | `0 8px 40px rgba(0,0,0,0.12)` |

## 按钮层级

| 层级 | 样式 |
|---|---|
| Primary | `bg-[#7ba5c4] text-white rounded-[12px]` |
| Secondary | `bg-transparent border border-[#7ba5c4] text-[#7ba5c4] rounded-[12px]` |
| Ghost | `bg-transparent text-[#6e6e73] hover:bg-black/5 rounded-[12px]` |
| Danger | `bg-[#c97a6e] text-white rounded-[12px]` |

## 整体布局框架

```
+------------------------------------------+
| 侧边栏 (240px)    | 主内容区              |
| +--------------+  | +------------------+  |
| | Logo + 品牌   |  | | 页面标题 + 面包屑  |  |
| |              |  | |                  |  |
| | 合同管理  ----+  | | 页面内容区       |  |
| | 知识库       |  | | (卡片/表格/表单) |  |
| | 报告        |  | |                  |  |
| | 审计日志    |  | |                  |  |
| |              |  | |                  |  |
| | ----------- |  | |                  |  |
| | 用户信息     |  | |                  |  |
| +--------------+  | +------------------+  |
+------------------------------------------+
```

- 侧边栏固定 240px，左侧常驻
- 主内容区 `max-w-[1200px]`，`py-8 px-10`
- 无独立顶栏，页面标题在内容区顶部

## 路由结构

| 路由 | 页面 | 说明 |
|---|---|---|
| `/contracts` | 合同列表 | 默认首页 |
| `/contracts/new` | 新建合同 | 表单页 |
| `/contracts/:id` | 合同详情 | Tab: 条款/审查结果/清单/报告 |
| `/knowledge` | 知识库管理 | 文档列表 + 上传 + 索引 |
| `/reports` | 报告中心 | 报告列表 |
| `/audit-logs` | 审计日志 | 筛选 + 分页表格 |

## 组件树

```
App.vue
+-- AppLayout.vue
    +-- Sidebar.vue (合同管理 / 知识库 / 报告 / 审计日志 + 用户信息)
    +-- <router-view>
        +-- ContractListPage.vue
        |   +-- SearchBar.vue
        |   +-- ContractCard.vue (×N)
        +-- ContractNewPage.vue
        +-- ContractDetailPage.vue
        |   +-- ContractInfoBar.vue (sticky)
        |   +-- ClausesTab.vue
        |   |   +-- ClauseList.vue
        |   +-- ReviewTab.vue
        |   |   +-- ReviewProgressBar.vue (SSE)
        |   |   +-- ClausePanel.vue (左)
        |   |   +-- ReviewDetailPanel.vue (右)
        |   +-- ChecklistTab.vue
        |   |   +-- RoleTabNav.vue (法务/采购/财务)
        |   |   +-- ChecklistItem.vue (×N)
        |   +-- ReportsTab.vue
        +-- KnowledgePage.vue
        |   +-- DocUploadZone.vue
        |   +-- KnowledgeDocCard.vue (×N)
        +-- ReportsPage.vue
        +-- AuditLogPage.vue
        |   +-- AuditFilterBar.vue
        |   +-- AuditLogTable.vue
```

## 页面设计

### 1. 合同列表页 (ContractListPage)

- 顶部：搜索框 + 品类/类型下拉筛选 + 新建按钮 (Primary)
- 中间：合同卡片网格 (2 列)
- 每张卡片 (glass-panel):
  - 标题 (16px Semibold)
  - 商品类型 + 合同类型标签 (pill)
  - 风险数量徽标 (高风险红色，中风险琥珀，低风险绿色)
  - 状态标签 + 更新时间 (13px, text-secondary)
- 空状态：居中插画 + "暂无合同，点击上方创建" + 新建按钮

### 2. 新建合同页 (ContractNewPage)

- 居中表单 (max-w-[640px])
- 字段：标题、商品类型 (select)、合同类型 (select)、相对方 (input)
- 每个字段 label 在上，input 在下，gap-2
- 提交按钮 Primary，底部固定

### 3. 合同详情页 (ContractDetailPage)

- 顶部 ContractInfoBar: 合同标题 + 基本信息 + 状态，毛玻璃 sticky top-0 z-10
- Tab 切换：条款 / 审查结果 / 角色清单 / 报告
- Tab 样式：下划线指示器，active tab 文字 `text-[#7ba5c4]`

#### 3a. 条款 Tab (ClausesTab)

- 左栏条款列表 (可滚动, max-h 填充)
- 每条：序号 + 条款类型标签 + 条款前 80 字预览
- 点击展开完整条款正文

#### 3b. 审查结果 Tab (ReviewTab) — 核心页面

- 顶部 SSE 进度条 (线状，填充色 `#7ba5c4`，文字显示 "正在审查 3/12 条款...")
- 下方左右分栏：
  - 左栏 (40%): 条款列表，每条显示审查状态图标 (loading/完成/有风险)
  - 右栏 (60%): 选中条款的审查详情
    - 风险等级徽标 (高/中/低)
    - 问题说明
    - 修改建议
    - 证据来源 (来源文档 + 相似度百分比 + 原文片段)
    - 复核按钮组 (确认/误报/需修改)

#### 3c. 角色清单 Tab (ChecklistTab)

- 顶部角色切换 (法务 / 采购 / 财务)，pill 按钮组
- 清单表格：条款 | 风险等级 | 审查项 | 状态 (待确认/已确认/需修改/不适用) | 操作
- 每行可展开，显示备注输入框 + 保存按钮

#### 3d. 报告 Tab (ReportsTab)

- 已生成报告列表
- 每条：格式标签 (md/docx) + 状态 + 生成时间 + 下载按钮
- 顶部新建报告按钮：下拉选择格式

### 4. 知识库页 (KnowledgePage)

- 顶部上传区域 (虚线边框拖拽区，支持点击上传)
- 下方知识文档卡片列表 (2 列)
- 每张卡片：标题 + 来源类型标签 + 索引状态 + 操作按钮 (上传文件/索引)
- 空状态提示

### 5. 报告中心页 (ReportsPage)

- 类似合同列表，显示所有报告记录
- 筛选：按合同、格式、状态
- 每条可下载或查看详情

### 6. 审计日志页 (AuditLogPage)

- 顶部筛选栏：合同 ID / 事件类型 (select) / 操作人 / 时间范围
- 下方表格：时间 | 事件类型 | 操作人 | 合同 ID | 详情
- 分页 (后端已支持 page/page_size)
- 表格行 hover 高亮

## 数据流

### Pinia Store

```
stores/
  contracts.js       — 合同列表 + 当前合同 + CRUD
  review.js          — 审查任务 + SSE 事件流 + 审查结果
  checklist.js       — 角色清单 + 状态更新
  knowledge.js       — 知识文档 + 上传/索引
  reports.js         — 报告任务 + 列表
  audit.js           — 审计日志查询
  user.js            — 当前模拟用户 (USER-001 ~ USER-004)
```

### SSE 流式处理 (审查结果页)

```
ContractDetailPage.vue
  → POST /api/contracts/:id/review-tasks (创建审查任务)
  → EventSource GET /api/review-tasks/:taskId/events
  → 解析事件: clause_started / clause_completed / task_completed / heartbeat
  → 更新 Pinia review store
  → ReviewTab.vue 响应式渲染进度条 + 实时结果
```

## 状态覆盖

每个页面需要考虑以下状态：

| 状态 | 处理方式 |
|---|---|
| 加载中 | 骨架屏 (Skeleton)，匹配最终布局形状 |
| 空数据 | 居中插画 + 提示文字 + 操作引导按钮 |
| 错误 | 页面顶部 toast / 内联错误消息 |
| 404 | 统一 404 页面 |

### 骨架屏原则

- 不使用通用圆形 spinner
- 卡片页: 矩形骨架占位，灰色脉冲动画
- 表单页: 输入框高度骨架占位
- 表格页: 行骨架，匹配实际列宽

## Tailwind 配置要点

```js
// tailwind.config.js
module.exports = {
  content: ['./index.html', './src/**/*.{vue,js}'],
  theme: {
    extend: {
      colors: {
        accent: '#7ba5c4',
        'accent-hover': '#6493b5',
        'risk-high': '#c97a6e',
        'risk-medium': '#c9a96e',
        'risk-low': '#7a9e7e',
        'text-primary': '#1d1d1f',
        'text-secondary': '#6e6e73',
        'page-bg': '#f5f5f7',
      },
      borderRadius: {
        btn: '12px',
        card: '16px',
        input: '10px',
        modal: '20px',
      },
    },
  },
}
```

## 移动端适配

- 侧边栏在 `< 768px` 时收起，通过汉堡图标展开 overlay
- 卡片网格在 `< 768px` 时变为单列
- 审查结果页左右分栏在 `< 768px` 时变为上下堆叠
- 表格在 `< 768px` 时横向滚动

## 实现计划概要

1. 脚手架初始化: `pnpm create vite frontend -- --template vue`
2. 安装依赖: vue-router, pinia, tailwindcss, @phosphor-icons/vue
3. 全局布局: AppLayout + Sidebar + router-view
4. Stores: contracts, review, checklist, knowledge, reports, audit, user
5. 页面逐页实现: 合同列表 → 新建合同 → 合同详情 (含 4 个 Tab) → 知识库 → 报告中心 → 审计日志
6. SSE 流式集成: EventSource 连接 + Pinia 状态驱动 UI
7. 骨架屏 + 空状态 + 错误处理
8. 移动端适配
