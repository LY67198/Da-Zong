# Python 代码注释与类型注解规范

> 从 CLAUDE.md 迁移而来（2026-06-27）。所有 Python 代码必须遵循以下规范。

## 1. 模块级文档字符串

每个 `.py` 文件开头必须有中文 `"""模块简要说明"""`，描述该模块在系统中的职责。

```python
"""合同服务层 — 合同 CRUD 和条款拆分引擎。

Week 1 MVP: 基于正则表达式的段落级拆分 + 关键词匹配条款分类。
Week 2 将引入 LangChain TextSplitter 替代正则拆分。
"""
```

## 2. 类文档字符串

所有类必须有中文文档字符串，说明类的用途和关键设计点。

```python
class SSEManager:
    """SSE 事件管理器 — 基于 asyncio.Queue 的发布/订阅模型。

    每个审查任务 (task_id) 对应一个独立的队列：
    - create_queue: 审查任务开始时创建
    - subscribe: 前端连接 SSE 端点时开始消费
    - publish: 后端审查进度推进时推送事件
    - remove_queue: 连接断开或任务完成后清理
    """
```

## 3. 函数/方法文档字符串

所有函数必须有中文文档字符串，复杂函数需包含 `Args:` 和 `Returns:` 块。

```python
def set_contract_text(contract_id: str, text: str) -> Optional[ContractResponse]:
    """设置合同原文并立即触发条款拆分流水线。

    执行流程：
    1. 保存 raw_text，状态置为"待解析"
    2. 调用 _split_clauses 进行正则分段 → 关键词分类 → 持久化
    3. 返回更新后的合同

    Args:
        contract_id: 合同唯一标识
        text: 合同全文

    Returns:
        更新后的合同对象，失败返回 None
    """
```

## 4. 类型注解

- **所有函数必须有显式返回类型注解**（包括 `-> None`）
- **所有函数参数必须有类型注解**
- 内部辅助函数（`_` 前缀）同样遵循上述规则
- 使用 `Optional[...]` 而非 `... | None`（保持 3.10 兼容，统一风格）

## 5. Pydantic 模型 & Enum 注解

- 每个 Enum 类必须有中文单行文档字符串
- 每个 BaseModel 子类必须有中文文档字符串
- 所有 Field 必须包含 `description=` 参数

```python
class CommodityType(str, Enum):
    """大宗商品品类枚举。"""
    COAL = "煤炭"
    STEEL = "钢材"

class ContractCreate(BaseModel):
    """创建合同请求体。"""
    title: str = Field(..., description="合同名称")
```

## 6. 行内注释

- 行内注释使用中文
- 使用 `# ──` 分隔符对相关逻辑进行分组，如 `# ── 合同 CRUD ──`
- 使用 `# startup:` / `# shutdown:` 标记生命周期相关操作

## 7. API 路由函数

- 路由函数文档字符串不需要 Args/Returns（FastAPI 自动生成文档），但需有中文说明
- 有非平凡参数（如文件上传、路径参数）的路由函数应包含 Args 说明

## 8. 全局单例注释

```python
# 全局 SSE 管理器单例
sse_manager = SSEManager()
```
