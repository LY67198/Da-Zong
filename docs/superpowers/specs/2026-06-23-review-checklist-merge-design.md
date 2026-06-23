# 审查结果整合角色归属与核验 — 设计文档

**日期:** 2026-06-23
**类型:** 前端 UX 重构
**范围:** 纯前端，4 文件修改

## 目标

将"角色清单"Tab 的角色归属和核验状态整合进"审查结果"Tab，消除冗余的 Tab 切换，让用户在同一视图内完成角色感知的审查核验。

## 动机

- 审查结果和角色清单已通过后端联动（审查结果确认 → 清单自动确认），分开两个 Tab 造成重复操作
- 用户需要在审查结果和清单之间来回切换查看核验状态
- 单角色归属重构后（每条审查结果只关联一个角色），角色信息可以直接标记在审查结果上

## 设计

### 左侧条款列表 (ClausePanel.vue)

每个条款条目新增两个标记：

```
条款 #3  高风险  法务  ● 已核验
条款 #5  中风险  采购  ○ 未核验
条款 #8  低风险  财务  ● 已确认
条款 #2  无明显风险  法务  ○ 未核验
```

**角色徽标：**
- 从 `role_checklist` 字段判定归属角色：第一个非空 role key 即为该结果的归属角色
- 显示为文字徽标：法务 / 采购 / 财务
- 管理员视角显示所有条款及其各自角色
- 角色用户只看自己角色的条款（现有 `filteredResults` 逻辑不变）

**核验状态指示器：**
- 从 `human_status` 判定：
  - `null` / `undefined` → 灰色圆点 + "未核验"
  - `已确认` → 绿色圆点 + "已核验"
  - `误报` → 橙色圆点 + "误报"
  - `需修改` → 橙色圆点 + "需修改"
- 无明显风险的条款（`need_human_review: false`）可以不显示核验状态

**布局调整：**
- 现有每行：图标 + 条款编号 + 风险徽标
- 新增：角色徽标 + 核验状态点，放在风险徽标后面

### 右侧审查详情 (ReviewDetailPanel.vue)

头部风险等级旁新增角色标签：

```
高风险  价格条款  [法务]
```

- 显示当前审查结果归属的角色
- 角色信息从 `role_checklist` 提取

人工复核按钮和状态文字保持不变（已有限制：仅当前角色关联的条款显示按钮）。

### Tab 导航 (ContractDetailPage.vue)

- 移除 `{ key: 'checklist', label: '角色清单' }`
- 移除 `ChecklistTab` 组件导入
- 移除相关条件渲染

### 移除的组件

- `ChecklistTab.vue` — 不再渲染，保留文件不删除（避免 breaking import）
- `RoleTabNav.vue` — 不再使用

## 不变的部分

- 后端 API 完全不变
- `review.js` / `checklist.js` stores 不变（checklist store 仍用于复核联动刷新）
- 审查结果确认 → 清单自动联动逻辑不变
- 角色过滤逻辑（`canReview`、`filteredResults`）不变
- 角色切换（侧边栏）驱动内容变化的行为不变

## 涉及文件

| 文件 | 变更 |
|---|---|
| `frontend/src/components/ClausePanel.vue` | 新增角色徽标 + 核验状态指示器 |
| `frontend/src/components/ReviewDetailPanel.vue` | 头部新增角色标签 |
| `frontend/src/views/ContractDetailPage.vue` | 移除 checklist tab + 导入 |
| `frontend/src/views/ChecklistTab.vue` | 不再渲染（保留文件） |

## 辅助函数

在 ClausePanel 中新增两个轻量工具函数：

```js
// 从 role_checklist 判定归属角色
function getPrimaryRole(roleChecklist) {
  if (!roleChecklist) return null
  if (roleChecklist.legal?.length > 0) return '法务'
  if (roleChecklist.procurement?.length > 0) return '采购'
  if (roleChecklist.finance?.length > 0) return '财务'
  return null
}

// 核验状态 → 显示文字
function verificationLabel(status) {
  if (!status) return '未核验'
  if (status === '已确认') return '已核验'
  return status  // 误报 / 需修改
}
```
