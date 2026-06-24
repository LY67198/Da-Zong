# Ragas 评估框架修复：ContextRecall nan 问题

## 问题

Ragas 评估中 `ContextRecall` 始终返回 `nan`。

## 根因

1. `InstructorModelArgs` 默认 `max_tokens=1024`，对 Ragas 结构化输出（LLM 输出 JSON 判定）来说太小
2. 长 `ground_truth` 文本导致 `IncompleteOutputException`，结构化输出截断
3. `_create_judge_llm()` 尝试通过 `llm_factory(model_args={"max_tokens": 4096})` 覆盖，但 `InstructorAdapter.create_llm()` 内部硬编码了 `model_args=InstructorModelArgs()`，导致参数冲突

## 修复

### 1. `_create_judge_llm()` — 直接构造 InstructorLLM

绕过 `llm_factory`，用 `InstructorLLM` + `InstructorModelArgs(max_tokens=4096)` 直接构造，获得精确控制。

### 2. 评测切换为 `ground_truth`

max_tokens 修复后，LLM 能处理完整 `ground_truth` 文本，不再需要退而用短 `reference`。

## 涉及文件

- `backend/tests/test_rag_evaluation.py` — 仅此一文件

## 不涉及

- `eval_data.json`、`rag/engine.py`、`pyproject.toml`、`uv.lock`
