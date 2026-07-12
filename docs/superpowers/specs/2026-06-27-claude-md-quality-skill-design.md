# CLAUDE.md Quality Skill Design

## 目标

创建一个全局 skill，确保所有项目的 CLAUDE.md 保持高质量、精简、信息密度高。跨项目可用，不绑定当前项目。

## 核心原则

- **CLAUDE.md 是结论的沉淀，不是过程的记录**
- **只保留 agent 每轮都需要知道的核心信息**
- **历史、日志、Bug 列表属于 `docs/` 目录**
- **用户始终控制最终内容，skill 只提供建议**

## 两个命令

### `/claude-md:check` — 质量扫描

扫描当前项目的 CLAUDE.md，输出分级结果：

**检查项：**

| 类别 | 规则 | 严重度 |
|---|---|---|
| 行数 | 超过 200 行 | ERROR |
| 行数 | 超过 150 行但未超 200 | WARN |
| 必需段落 | 缺少：项目概述 / 技术栈 / 核心约束 / 常用命令 / 当前状态 | ERROR |
| 目录结构 | 缺失或过于简略 | WARN |
| 过程信息 | Bug 修复历史超过 3 条 | WARN |
| 过程信息 | 出现 commit 列表、逐日开发日志 | ERROR |
| 过程信息 | 出现文件变更清单、逐文件修改记录 | ERROR |
| 结构质量 | 明显重复信息（同一信息出现两处以上） | WARN |
| 当前状态 | 状态描述超过 20 行 | WARN |
| 目录结构 | 无目录结构段或过于简略 | WARN |

**输出格式：**

```
CLAUDE.md 质量报告
━━━━━━━━━━━━━━━━━━
📏 行数: 523 / 200  ❌ 超标
✓ 项目概述: 通过
✓ 技术栈: 通过
❌ 目录结构: 缺失
✓ 核心约束: 通过
✓ 常用命令: 通过
⚠️  当前状态: 47 行（建议 ≤20）
❌ Bug 历史: 12 条（建议 ≤3）
❌ commit 列表: 检测到

结果: ❌ 不通过（3 ERROR / 2 WARN）
建议: 运行 /claude-md:slim 自动拆分
```

**触发方式：**
- 手动: `/claude-md:check`
- 自动: 通过 hook 在编辑 CLAUDE.md 后触发（见下方 Hook 配置）

### `/claude-md:slim` — 瘦身拆分

**三步流程：**

**Step 1 — 分析**
扫描 CLAUDE.md，将内容分类：
- 🟢 **核心信息**：项目概述、技术栈、目录结构、核心约束、常用命令、当前状态（≤20 行）
- 🟡 **可归档**：Bug 修复历史、开发日志、commit 列表、文件变更记录、周报摘要
- 🔴 **可删除**：完全过时且无归档价值的信息

**Step 2 — 提案**
向用户展示删减计划（不执行），格式：

```
CLAUDE.md 瘦身提案
━━━━━━━━━━━━━━━━━━
🟢 保留在 CLAUDE.md (约 120 行):
   - 项目概述、技术栈、目录结构、核心约束、常用命令
   - 当前状态精简至 15 行

🟡 迁移到 docs/PROJECT_HISTORY.md (约 350 行):
   - Bug 修复历史 (12 条)
   - 开发日志 (Week 1-3)
   - commit 变更记录

🔴 建议删除 (约 30 行):
   - 重复的技术栈描述 (line 45-52 与 line 12-18 重复)
   - 已废弃的目录结构说明

是否执行？（yes / 调整后执行 / no）
```

等待用户确认。用户说"保留 XX"、"改 XX"时，更新提案再确认。

**Step 3 — 执行**
- 重写 CLAUDE.md（只保留 🟢 内容）
- 创建/更新 `docs/PROJECT_HISTORY.md`（追加 🟡 内容）
- 如有 `backend/`、`frontend/` 子项目且相关约定充分，可提议拆分 `backend/CLAUDE.md`、`frontend/CLAUDE.md`
- 修改后自动跑一次 `check` 验证结果

### Hook 配置 — 自动触发 check

编辑 CLAUDE.md 并保存后自动运行 `check`。配置方式：在 `~/.claude/settings.json` 中注册 hook：

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": {
          "tool": "Edit|Write",
          "path": "CLAUDE.md"
        },
        "action": "skill",
        "skill": "claude-md-quality",
        "command": "check"
      }
    ]
  }
}
```

此 hook 在用户使用 Edit/Write 工具修改 CLAUDE.md 后自动触发 check，有警告时提醒用户，不阻断操作。

## Skill 文件结构

```
claude-md-quality/
├── SKILL.md              # 入口：两个命令的分发逻辑
├── QUALITY_RULES.md      # 完整质量规则（可独立更新）
└── ARCHIVE_TEMPLATE.md   # PROJECT_HISTORY.md 模板
```

## 行为约束

- **只读检查**：`check` 只读不写，绝不修改任何文件
- **提案制**：`slim` 必须先展示计划、等用户确认、再执行
- **不做猜测**：不确定某段内容是否重要时，标为 🟡 询问用户，绝不擅自删除
- **跨项目兼容**：不依赖特定项目结构，在任何 git 仓库中都能运行
- **用户覆盖**：用户标注 `<!-- keep -->` 的内容永不建议删除

## 全局安装

此 skill 安装到用户级 skill 目录（`~/.claude/skills/claude-md-quality/`），所有项目共享。hook 配置写入 `~/.claude/settings.json`，也是全局生效。

## 与现有 superpowers 的关系

独立 skill，不依赖 superpowers。可与 `brainstorming`、`writing-plans` 等 skill 配合使用——头脑风暴后只把定论写入 CLAUDE.md，然后 `check` 验证质量。
