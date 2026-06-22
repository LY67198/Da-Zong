# 报告仪表盘 & 合同删除 设计文档

**日期:** 2026-06-22
**状态:** 待实现
**分支:** dev

---

## 1. 概述

两个独立功能打包实现：

| 功能 | 说明 |
|---|---|
| 报告仪表盘 | 将 `/reports` 从占位页改为全局报告统计 + 列表页 |
| 删除合同 | 新增合同删除能力，级联清除关联数据 |

---

## 2. 报告仪表盘

### 2.1 现状

`ReportsPage.vue`（`/reports`）当前只有一句提示文字 + "前往合同列表"链接，无实际功能。合同详情页的 `ReportsTab.vue` 负责单合同的报告生成/下载。

### 2.2 目标

报告仪表盘作为全局视图（侧边栏"报告中心"入口），展示：

- **4 个统计卡片:** 总报告数 / 已完成 / 处理中 / 失败
- **筛选栏:** 按状态、按合同筛选
- **报告列表:** 报告 ID、合同名（可点击跳转）、格式（MD/DOCX 徽标）、状态、时间、下载按钮（仅已完成可用）

`ReportsTab.vue` 保持不变。

### 2.3 后端

**新增 `GET /api/reports`**

```
GET /api/reports?limit=20&offset=0&status=已完成&contract_id=CT-0001
```

响应体：

```json
{
  "stats": {
    "total": 12,
    "completed": 8,
    "processing": 2,
    "failed": 2
  },
  "items": [
    {
      "id": "rpt-xxx",
      "contract_id": "CT-0001",
      "contract_title": "钢材销售合同_宝钢热轧卷板",
      "format": "md",
      "status": "已完成",
      "generated_by": "USER-001",
      "created_at": "2026-06-22T10:30:00",
      "updated_at": "2026-06-22T10:30:05"
    }
  ]
}
```

实现：

- `report_service.get_all_reports(limit, offset, status_filter, contract_id_filter)` — 遍历 `mock/report_tasks.json`，关联 `mock/contracts.json` 获取合同标题，排序后返回
- 注册到 `main.py` 路由

可选查询参数 `status`、`contract_id` 用于前端筛选。

### 2.4 前端

**改造文件:**

| 文件 | 改动 |
|---|---|
| `views/ReportsPage.vue` | 完全重写，统计卡片 + 筛选 + 报告列表 |
| `stores/reports.js` | 新增 `fetchAllReports()` action |
| `utils/api.js` | 新增 `getAllReports(params)` |

**不改:** `ReportsTab.vue`、`ReportCard.vue`

组件复用：
- `SearchBar` — 不需要，使用简单的 `<select>` 筛选
- `SkeletonCard` — 加载态
- `EmptyState` — 空数据态
- `Toast` — 下载失败提示
- 图标：`PhFiles`、`PhDotsThreeOutline` 等

---

## 3. 删除合同

### 3.1 目标

在合同列表卡片上提供删除入口，确认后级联删除。

### 3.2 级联删除范围

| 数据 | 是否删除 |
|---|---|
| 合同记录 (contracts.json) | 删除 |
| 条款 (clauses.json) | 删除 |
| 审查任务 (review_tasks.json) | 删除 |
| 审查结果 (review_results.json) | 删除 |
| 清单 (checklists.json) | 删除 |
| 报告任务 (report_tasks.json) | 删除 |
| 报告文件 (reports/ 目录) | 删除对应文件 |
| 审计日志 (audit_logs.json) | **保留**（不可变日志） |

### 3.3 后端

**新增 `DELETE /api/contracts/{id}`**

```
DELETE /api/contracts/CT-0001
→ 200 { "deleted": true, "contract_id": "CT-0001" }
→ 404 合同不存在
```

实现位置：`api/contracts.py` 新增路由 + `services/contract_service.py` 新增 `delete_contract()` 方法。

审计埋点：记录 `contract_deleted` 事件到审计日志。

### 3.4 前端

**改造文件:**

| 文件 | 改动 |
|---|---|
| `components/ContractCard.vue` | 添加 hover 可见的删除按钮 (x 图标) + 确认弹窗 |
| `stores/contracts.js` | 新增 `deleteContract(id)` action |
| `utils/api.js` | 新增 `deleteContract(id)` |

**交互流程:**

1. 鼠标 hover 卡片 → 右上角出现 x 按钮
2. 点击 x → 弹出确认对话框（合同名、红色警告"不可撤销"、说明关联数据一并删除但审计日志保留）
3. 确认 → 调用 API → 成功后从列表移除 + Toast 提示
4. 取消 → 关闭弹窗

确认弹窗用内联 modal（不引入新依赖），使用 `Teleport` 到 body。

---

## 4. 测试要点

### 报告仪表盘

- [ ] `GET /api/reports` 返回正确统计和列表
- [ ] 空数据时返回 `{ stats: { total: 0, ... }, items: [] }`
- [ ] 筛选参数生效
- [ ] 前端页面加载态 / 空态 / 正常态均正确渲染

### 删除合同

- [ ] `DELETE /api/contracts/{id}` 级联删除所有关联数据
- [ ] 删除不存在的合同返回 404
- [ ] 审计日志保留且记录了 contract_deleted 事件
- [ ] 前端确认弹窗正常弹出和关闭
- [ ] 删除后列表实时更新
- [ ] 连续删除两张卡片不出错

---

## 5. 文件变更清单

```
修改:
  backend/app/main.py                  — 注册 GET /api/reports 路由
  backend/app/services/report_service.py — 新增 get_all_reports()
  backend/app/api/report.py            — 新增 list_all_reports 端点
  backend/app/services/contract_service.py — 新增 delete_contract()
  backend/app/api/contracts.py         — 新增 DELETE 端点
  backend/app/schemas/report.py        — 新增 ReportListResponse 模型（可选）
  frontend/src/views/ReportsPage.vue   — 完全重写
  frontend/src/stores/reports.js       — 新增 fetchAllReports
  frontend/src/utils/api.js            — 新增 getAllReports, deleteContract
  frontend/src/stores/contracts.js     — 新增 deleteContract
  frontend/src/components/ContractCard.vue — 新增删除按钮 + 确认弹窗
```

---

## 6. 不做

- 不新增 npm 依赖（弹窗用内联实现）
- 不改变 ReportsTab.vue 的行为
- 不提供批量删除
- 不提供软删除 / 回收站
- 不修改审计日志（不增删改，仅保留 contract_deleted 事件埋点）
