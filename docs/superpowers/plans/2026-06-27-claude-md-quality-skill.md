# CLAUDE.md Quality Skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create a global skill (`claude-md-quality`) with two commands — `check` for quality scanning, `slim` for proposal-based splitting — plus a hook that auto-triggers check when CLAUDE.md is edited.

**Architecture:** Two standalone skills (`claude-md-check`, `claude-md-slim`) in `~/.claude/skills/` sharing a common QUALITY_RULES.md. Both are pure-instruction skills — Claude reads the instructions and executes them. No code, no dependencies.

**Tech Stack:** Markdown (skill files), JSON (settings.json hook config). No programming languages.

---

## File Map

```
~/.claude/skills/
├── claude-md-quality/
│   ├── QUALITY_RULES.md          # Shared quality rules reference
│   └── ARCHIVE_TEMPLATE.md       # Template for generated PROJECT_HISTORY.md
├── claude-md-check/
│   └── SKILL.md                  # /claude-md-check entry point
└── claude-md-slim/
    └── SKILL.md                  # /claude-md-slim entry point

~/.claude/
    └── settings.json             # MODIFY: add PostToolUse hook
```

**Design decisions:**
- Two separate skills rather than one skill with modes — so each can be invoked by its own slash command
- Shared QUALITY_RULES.md — both skills reference the same rules, one place to update
- `claude-md-quality/` folder holds shared assets, `claude-md-check/` and `claude-md-slim/` each hold their own SKILL.md
- Hook uses `PostToolUse` on Edit/Write of CLAUDE.md — just notifies, doesn't auto-execute slim (slim always requires user confirmation)

---

### Task 1: Create QUALITY_RULES.md

**Files:**
- Create: `~/.claude/skills/claude-md-quality/QUALITY_RULES.md`

- [ ] **Step 1: Create the directory and file**

```bash
mkdir -p ~/.claude/skills/claude-md-quality
```

- [ ] **Step 2: Write QUALITY_RULES.md**

Write this file with the complete quality rules that both check and slim reference:

```markdown
# CLAUDE.md Quality Rules

## 1. Line Count
- **ERROR**: Over 200 lines — split needed
- **WARN**: Over 150 lines but ≤200 — consider splitting soon

## 2. Required Sections

Every CLAUDE.md MUST include these sections:

| # | Section | Typical Content |
|---|---------|-----------------|
| 1 | 项目概述 | What this project does in 1-2 sentences |
| 2 | 技术栈 | Languages, frameworks, key dependencies |
| 3 | 目录结构 | High-level folder layout (tree or list) |
| 4 | 核心约束 | Non-negotiable rules (no databases, must use SSE, etc.) |
| 5 | 常用命令 | Start, test, build, lint commands |
| 6 | 当前状态 | Current phase, recent completions (≤20 lines) |

A section is considered "present" if it has a heading (any level) that clearly names it and at least one line of substantive content.

## 3. Forbidden Content

These patterns indicate **process information** that belongs in `docs/PROJECT_HISTORY.md`, not in CLAUDE.md:

| Pattern | Severity | Detection |
|---------|----------|-----------|
| Bug fix history (>3 entries) | WARN | Table or list with "Bug" header and 4+ rows |
| Commit lists | ERROR | 3+ lines starting with commit hashes (7+ hex chars) |
| Day-by-day development logs | ERROR | Dates in sequence like "YYYY-MM-DD:" or "MM-DD:" appearing 5+ times in a list |
| File change manifests | ERROR | Repeated pattern of "涉及文件:" followed by file trees or lists |
| Weekly progress summaries | ERROR | "Week N" sections with task breakdowns |

## 4. Structure Quality

- **WARN**: Same factual claim appearing in 2+ distinct sections (e.g., tech stack listed both in "技术栈" and again in "Week 1" log)
- **WARN**: "当前状态" section longer than 20 lines
- **WARN**: Directory structure missing or too vague (e.g., just "standard project layout")

## 5. User Override

- Content wrapped in `<!-- keep -->` ... `<!-- /keep -->` HTML comments is NEVER flagged for removal
- Content marked with `<!-- keep -->` on its own line protects the following paragraph/section

## 6. Severity Mapping

| Severity | Meaning | Action |
|----------|---------|--------|
| ERROR | Must fix | Blocks CI/quality gate |
| WARN | Should fix | Advisory, doesn't block |
| PASS | OK | — |
```

- [ ] **Step 3: Commit**

Not committing yet — will commit all files together at end.

---

### Task 2: Create ARCHIVE_TEMPLATE.md

**Files:**
- Create: `~/.claude/skills/claude-md-quality/ARCHIVE_TEMPLATE.md`

- [ ] **Step 1: Write ARCHIVE_TEMPLATE.md**

```markdown
# [Project Name] — Project History

> **Auto-generated** by `/claude-md-slim` on [date].
> This file archives process-level information removed from CLAUDE.md.
> CLAUDE.md now contains only the current, essential project context.
>
> To restore any section back to CLAUDE.md, copy it over and wrap it in:
> `<!-- keep -->` ... `<!-- /keep -->`

---

## Migrated Content

<!-- ARCHIVE_CONTENT -->
[Content migrated from CLAUDE.md will be placed here]
<!-- /ARCHIVE_CONTENT -->
```

- [ ] **Step 2: Commit**

Not committing yet.

---

### Task 3: Create claude-md-check Skill

**Files:**
- Create: `~/.claude/skills/claude-md-check/SKILL.md`

- [ ] **Step 1: Create directory**

```bash
mkdir -p ~/.claude/skills/claude-md-check
```

- [ ] **Step 2: Write SKILL.md**

```markdown
---
name: claude-md-check
description: Scan CLAUDE.md for quality issues — line count, required sections, forbidden content patterns. Outputs a pass/warn/error report. Never modifies any files. Triggers on "check claude.md", "检查 claude.md", "claude.md 质量".
---

# CLAUDE.md Quality Check

Scan the current project's CLAUDE.md against quality rules and output a formatted report. **Never modify files.** This is read-only analysis.

## Execution

1. **Locate CLAUDE.md** — Check project root first, then `./CLAUDE.md`, `.claude/CLAUDE.md`. If not found, report "No CLAUDE.md found" and stop.

2. **Read quality rules** — Read `~/.claude/skills/claude-md-quality/QUALITY_RULES.md` for the complete rule set. Use those rules as the authoritative reference.

3. **Evaluate** — Check each rule:
   - Count lines. If >200 = ERROR, if >150 = WARN.
   - Check for each required section (项目概述, 技术栈, 目录结构, 核心约束, 常用命令, 当前状态). Missing = ERROR.
   - Scan for forbidden patterns (commit lists, day-by-day logs, file change manifests). Match = ERROR.
   - Count bug fix entries. >3 = WARN.
   - Check for duplicate information across sections. WARN if found.
   - Check 当前状态 section length. >20 lines = WARN.
   - Check 目录结构 quality. Too vague = WARN.

4. **Respect overrides** — Content inside `<!-- keep -->` ... `<!-- /keep -->` is skipped and never flagged.

5. **Output the report** — Use this exact format:

```
CLAUDE.md 质量报告
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📏 行数: {N} / 200  {PASS/❌ 超标/⚠️  接近上限}

Section checks:
  ✓ 项目概述: {PASS/❌ 缺失}
  ✓ 技术栈: {PASS/❌ 缺失}
  ✓ 目录结构: {PASS/❌ 缺失}
  ✓ 核心约束: {PASS/❌ 缺失}
  ✓ 常用命令: {PASS/❌ 缺失}
  ⚠️  当前状态: {N} 行 (建议 ≤20) {PASS/⚠️  过长}

Forbidden content:
  ❌ Bug 修复历史: {N} 条 (建议 ≤3) {PASS/⚠️  超标}
  ❌ Commit 列表: {检测到/未检测到}
  ❌ 逐日开发日志: {检测到/未检测到}
  ❌ 文件变更清单: {检测到/未检测到}

结构质量:
  ⚠️  重复信息: {检测到/未检测到}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
结果: {✅ 通过 / ⚠️  警告 / ❌ 不通过} ({N} ERROR / {N} WARN)
建议: {run /claude-md-slim / 手动精简 / —}
```

6. **Do NOT modify any files.** The report goes to the conversation output only.

## Edge Cases

- **No CLAUDE.md found**: Output "当前项目未找到 CLAUDE.md" and suggest creating one.
- **CLAUDE.md is empty**: Report all required sections as missing.
- **CLAUDE.md is under 50 lines**: Check if it has all required sections — if missing, report which are absent. Don't flag "too short" as an error — brevity is good.
- **Multiple CLAUDE.md files**: Check the one at project root first. If there are also `backend/CLAUDE.md` or `frontend/CLAUDE.md`, note them and ask if the user wants to check those too.
```

- [ ] **Step 3: Commit**

Not committing yet.

---

### Task 4: Create claude-md-slim Skill

**Files:**
- Create: `~/.claude/skills/claude-md-slim/SKILL.md`

- [ ] **Step 1: Create directory**

```bash
mkdir -p ~/.claude/skills/claude-md-slim
```

- [ ] **Step 2: Write SKILL.md**

```markdown
---
name: claude-md-slim
description: Split a bloated CLAUDE.md into core context + docs/PROJECT_HISTORY.md archive. Always shows proposal first, waits for user confirmation, never deletes user-protected content. Triggers on "slim claude.md", "瘦身 claude.md", "精简 claude.md", "拆分 claude.md".
---

# CLAUDE.md Slim — 瘦身拆分

Split a bloated CLAUDE.md into:
- **精简 CLAUDE.md** — only the core info agents need every turn
- **docs/PROJECT_HISTORY.md** — archived process history, searchable but not loaded each session

**This is proposal-first.** You NEVER modify files without explicit user confirmation. The user controls every decision.

## Three-Step Process

### Step 1: Analyze

1. Read the project's CLAUDE.md.
2. Read `~/.claude/skills/claude-md-quality/QUALITY_RULES.md` for categorization criteria.
3. Classify every section and significant block of content:

| Category | Icon | Criteria | Destination |
|----------|------|----------|-------------|
| **Core** | 🟢 | Required sections (项目概述, 技术栈, 目录结构, 核心约束, 常用命令), current status trimmed to ≤20 lines | CLAUDE.md |
| **Archive** | 🟡 | Bug fix history, commit lists, daily/weekly dev logs, file change manifests, past-week summaries, completed feature lists with dates | docs/PROJECT_HISTORY.md |
| **Delete** | 🔴 | Information that contradicts current code state, duplicate sections, completely obsolete notes with no historical value | Removed |

4. **Respect user overrides**: Any content wrapped in `<!-- keep -->` ... `<!-- /keep -->` stays in CLAUDE.md no matter what.

5. If unsure whether something is core or archive, mark it 🟡 and ASK the user.

### Step 2: Propose

Present the proposal in this exact format:

```
CLAUDE.md 瘦身提案
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🟢 保留在 CLAUDE.md (约 {N} 行):
   - {section summary 1}
   - {section summary 2}
   ...

🟡 迁移到 docs/PROJECT_HISTORY.md (约 {N} 行):
   - {section summary 1}
   - {section summary 2}
   ...

🔴 建议删除 (约 {N} 行):
   - {reason 1}
   - {reason 2}
   ...

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
是否执行？（yes / 告诉我需要调整什么 / no）
```

If there are subdirectory CLAUDE.md candidates (e.g., `backend/` and `frontend/` each have conventions worth separating), add:

```
📁 建议分层:
   - 创建 backend/CLAUDE.md (约 {N} 行) — {what it covers}
   - 创建 frontend/CLAUDE.md (约 {N} 行) — {what it covers}
```

**Wait for user response.** Do not proceed until the user says "yes", "执行", "可以", or similar. If the user says "保留 X", "X 留在 CLAUDE.md", "删除 Y 但不要创建 PROJECT_HISTORY", etc., update the proposal and ask again.

### Step 3: Execute

Only after user confirms:

1. **Create `docs/PROJECT_HISTORY.md`** (if it doesn't exist, use the template from `~/.claude/skills/claude-md-quality/ARCHIVE_TEMPLATE.md`). If it exists, append new content with a date header.

2. **Rewrite CLAUDE.md** with only 🟢 content. Structure it cleanly:
   - Preserve the original section order where possible
   - Trim 当前状态 to ≤20 lines, keeping the most recent and important items
   - Ensure all required sections are present
   - Keep all `<!-- keep -->` protected content

3. **Create subdirectory CLAUDE.md files** if the user approved them. Each should follow the same quality rules.

4. **Auto-run check** — After writing, immediately run the same analysis as `/claude-md-check` and show the result so the user can verify the slim worked.

## Edge Cases

- **No CLAUDE.md**: Report "当前项目未找到 CLAUDE.md" and stop.
- **CLAUDE.md is already under 150 lines with all required sections**: Report "CLAUDE.md 已经足够精简，无需瘦身" and stop.
- **CLAUDE.md is under 50 lines**: Almost certainly doesn't need slimming. Report findings and suggest the user check content quality instead.
- **`docs/PROJECT_HISTORY.md` already exists**: Append to it (don't overwrite). Add a `## [date] — Slim run` heading before the new content.
- **User says "no"**: Stop. Do nothing.
- **User says "delete everything in 🔴 but don't create PROJECT_HISTORY"**: Respect this. Just remove 🔴 content from CLAUDE.md without archiving.
- **User is mid-edit**: If the file has unsaved changes (check git status), warn the user before proceeding.
```

- [ ] **Step 3: Commit**

Not committing yet.

---

### Task 5: Configure Hook for Auto-Check

**Files:**
- Modify: `~/.claude/settings.json`

- [ ] **Step 1: Read current settings.json**

```bash
cat ~/.claude/settings.json
```

- [ ] **Step 2: Add the PostToolUse hook**

If no hooks section exists, add it. If hooks already exist, merge:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": {
          "tool": "Edit|Write",
          "path_pattern": "CLAUDE\\.md$"
        },
        "action": "notify",
        "message": "💡 CLAUDE.md 已更新。建议运行 /claude-md-check 检查质量。"
      }
    ]
  }
}
```

Use the Edit tool to modify settings.json — change only what's needed, preserve all existing config.

> **Note:** If the exact hook format above doesn't match Claude Code's current hook spec, adjust to match. The key requirement is: after Edit or Write is used on any CLAUDE.md file, notify the user to run check.

- [ ] **Step 3: Verify settings.json is valid JSON**

```bash
python3 -c "import json; json.load(open('~/.claude/settings.json')); print('Valid JSON')"
```

Expected: `Valid JSON`

- [ ] **Step 4: Commit**

Not committing yet.

---

### Task 6: Verify — Run Check on Current CLAUDE.md

**Files:**
- None created/modified (read-only verification)

- [ ] **Step 1: Run /claude-md-check on the current project**

Invoke the just-installed skill and verify it:

1. Finds CLAUDE.md at `D:/DA-ZONG-project/CLAUDE.md`
2. Reports 779 lines (well over 200 → ERROR)
3. Reports Bug fix history >3 (WARN/ERROR)
4. Reports commit lists detected (ERROR)
5. Reports daily dev logs detected (ERROR)
6. Reports file change manifests detected (ERROR)
7. Result should be: ❌ 不通过

Expected: The check output matches the format defined in the skill and correctly identifies all issues.

- [ ] **Step 2: Commit**

Not committing — will commit in final task.

---

### Task 7: Verify — Run Slim on Current CLAUDE.md

**Files:**
- Will create: `D:/DA-ZONG-project/docs/PROJECT_HISTORY.md`
- Will modify: `D:/DA-ZONG-project/CLAUDE.md`

- [ ] **Step 1: Run /claude-md-slim in proposal mode**

Invoke the skill. It should:

1. Read the 779-line CLAUDE.md
2. Classify content into 🟢/🟡/🔴
3. Present a proposal WITHOUT modifying files

- [ ] **Step 2: Verify proposal is reasonable**

Check that:
- 🟢 includes: 项目概述, 技术栈, 目录结构, 核心约束, 常用命令, 当前状态 (trimmed)
- 🟡 includes: Bug history table, Week 1-3 dev logs, commit records, file change manifests
- 🔴 includes: duplicate content, obsolete info
- Proposal also suggests `backend/CLAUDE.md` and `frontend/CLAUDE.md` splits
- `<!-- keep -->` content (if any) is respected

- [ ] **Step 3: Say "no" to the proposal**

This is verification-only. Do NOT execute the slim on the current project unless the user separately asks for it. The CLAUDE.md content belongs to the user.

- [ ] **Step 4: Commit all skill files**

```bash
# No git repo under ~/.claude/skills/ (those are user-global, not in the project repo)
# The skill files are installed and ready to use.
# Verify they exist:
ls -la ~/.claude/skills/claude-md-quality/
ls -la ~/.claude/skills/claude-md-check/
ls -la ~/.claude/skills/claude-md-slim/
```

Output should show:
```
~/.claude/skills/claude-md-quality/:
  QUALITY_RULES.md
  ARCHIVE_TEMPLATE.md

~/.claude/skills/claude-md-check/:
  SKILL.md

~/.claude/skills/claude-md-slim/:
  SKILL.md
```

---

## Task Dependency Graph

```
Task 1 (QUALITY_RULES.md) ──┬── Task 3 (claude-md-check) ── Task 6 (verify check)
                            │
Task 2 (ARCHIVE_TEMPLATE)   ├── Task 4 (claude-md-slim) ── Task 7 (verify slim)
                            │
                            └── Task 5 (settings.json hook)
```

Tasks 1-2 are prerequisites for everything. Tasks 3-5 can run in parallel after 1-2 are done. Tasks 6-7 are verification steps.

## Commit Plan

All 5 files created in a single commit at the end of Task 7. Since the skill files are user-global (not in the project repo), they aren't committed to git. Only the plan file and spec (already in the project repo) are committed.
