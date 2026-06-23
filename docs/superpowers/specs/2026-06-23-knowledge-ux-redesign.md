# 知识库管理 UX 重构 & Bug 修复

## 问题诊断

### Bug: 上传后 has_file 缺失致重复上传

**根因**: `KnowledgeDocumentResponse` 未暴露 `has_file` 字段。前端拖拽上传流程（`onFileSelected`）虽然成功将文件传到后端并保存 `raw_text`，但随后的 `fetchAll()` 返回的文档数据不含 `has_file`，导致卡片 UI 仍显示"上传文件"按钮——用户以为上传失败，再次操作产生重复文档或二次上传。

**修复**:
1. `KnowledgeDocumentResponse` 新增 `has_file: bool`，从 `raw_text` 是否非空计算
2. `knowledge_service.py` 所有返回文档的地方补齐 `has_file`
3. 前端 `onFileSelected` 上传成功后直接修改本地 doc 对象而非依赖 `fetchAll()` 刷新

### Bug: 粘贴文本入库路径缺失

当前只有文件上传入口，无文本粘贴入口。

## 设计方案

### 1. 前端页面重构 (KnowledgePage.vue)

**布局变更**:

```
┌─────────────────────────────────────────────┐
│  知识库管理                                  │
│  ┌──────────────────────────┐ ┌──────────┐  │
│  │ 🔍 搜索知识文档...       │ │ + 创建文档│  │
│  └──────────────────────────┘ └──────────┘  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐     │
│  │ 文档卡片  │ │ 文档卡片  │ │ 文档卡片  │     │
│  └──────────┘ └──────────┘ └──────────┘     │
└─────────────────────────────────────────────┘
```

- **移除**: 内联创建表单 (标题+来源+按钮)、DocUploadZone 独立上传区
- **新增**: 搜索框（实时过滤标题）+ "创建文档"按钮

**搜索行为**:
- 前端过滤，不调后端
- 匹配 `doc.title` 包含搜索词（大小写不敏感）
- 搜索结果替换当前列表显示
- 清空搜索框恢复全部列表

### 2. 创建文档模态框 (CreateDocModal.vue)

```
┌───────────────────────────────────────┐
│  创建知识文档                     ✕   │
│───────────────────────────────────────│
│  文档标题  [_____________________]    │
│  来源类型  [法规 ▾]                   │
│                                       │
│  ┌─ 上传文件 ──────────────────────┐  │
│  │  📤 拖拽或点击上传              │  │
│  │  支持 .txt / .docx / .pdf       │  │
│  │  [已选文件名]                   │  │
│  └──────────────────────────────────┘  │
│              或                       │
│  ┌─ 粘贴文本 ──────────────────────┐  │
│  │  [                          ]   │  │
│  │  (textarea, min-h 120px)       │  │
│  └──────────────────────────────────┘  │
│                                       │
│              [取消]  [创建并入库]      │
└───────────────────────────────────────┘
```

**交互规则**:
- 标题必填，来源类型默认"法规"
- 上传文件和粘贴文本至少提供一个
- 两者都提供时优先使用上传文件
- 点击"创建并入库":
  1. POST 创建文档 (title + source_type + 可选 raw_text)
  2. 若选择了文件 → POST upload
  3. POST index
  4. 关闭弹窗，刷新列表
- 创建/上传/索引进度在按钮上显示（"创建中..." → "上传中..." → "索引中..."）

### 3. 文档详情模态框 (DocDetailModal.vue)

```
┌───────────────────────────────────────┐
│  文档标题                        ✕   │
│  法规 · 已索引 · 4 个分块            │
│───────────────────────────────────────│
│                                       │
│  文档正文内容...                      │
│  （大段滚动文本）                     │
│                                       │
│───────────────────────────────────────│
│              [下载文件]               │
└───────────────────────────────────────┘
```

**触发**: 点击文档卡片
**数据来源**: 新增 `GET /api/knowledge/documents/{id}/content` 返回 `raw_text` 全量正文
**下载**: 前端 `Blob` 下载 `.txt` 文件（无论原始格式，raw_text 均为文本）

### 4. 文档卡片微调 (KnowledgeDocCard.vue)

- 整个卡片变为可点击区域（cursor-pointer），点击打开详情
- 保留"索引"按钮（`has_file && !indexed` 时显示）
- 保留"重新上传"小字入口
- 移除卡片上的"上传文件"入口（统一到创建弹窗）

### 5. 后端修改

#### Schema (schemas/knowledge.py)
- `KnowledgeDocumentResponse` 新增 `has_file: bool = False`
- `KnowledgeDocumentCreate` 新增 `raw_text: Optional[str] = None`（粘贴文本场景）

#### Service (services/knowledge_service.py)
- `create_document`: 支持写入初始 `raw_text`
- 所有返回 `KnowledgeDocumentResponse` 处计算 `has_file = bool(item.get("raw_text"))`

#### API (api/knowledge.py)
- 新增 `GET /api/knowledge/documents/{doc_id}/content` → 返回 `{ doc_id, title, raw_text }`

## 涉及文件

| 操作 | 文件 | 说明 |
|------|------|------|
| 修改 | `frontend/src/views/KnowledgePage.vue` | 布局重构：搜索框+创建按钮替代表单+上传区 |
| 新增 | `frontend/src/components/CreateDocModal.vue` | 创建文档模态框（标题+来源+上传+粘贴） |
| 新增 | `frontend/src/components/DocDetailModal.vue` | 文档详情模态框（正文+下载） |
| 修改 | `frontend/src/components/KnowledgeDocCard.vue` | 卡片可点击、移除上传入口 |
| 修改 | `frontend/src/stores/knowledge.js` | 新增 content 获取、上传后更新本地状态 |
| 修改 | `frontend/src/utils/api.js` | 新增 getKnowledgeContent API |
| 修改 | `backend/app/schemas/knowledge.py` | has_file 字段、raw_text 创建参数 |
| 修改 | `backend/app/services/knowledge_service.py` | has_file 计算、raw_text 保存 |
| 修改 | `backend/app/api/knowledge.py` | 新增 content 端点 |
| 删除 | `frontend/src/components/DocUploadZone.vue` | 功能整合进 CreateDocModal |

## Scope 边界

- **不做**: 后端全文搜索（仅前端标题过滤）
- **不做**: 文档编辑/删除功能
- **不做**: 文档正文分页加载（raw_text 为完整文本，<5MB）
