# 知识库通用执行手册（PLAYBOOK）

> 本手册是 Claude Code 与 Codex 的通用规范入口。
> 平台差异只写在 `CLAUDE.md` / `AGENTS.md`，业务规范以本文为准。

---

## 1. 目标

- 一份知识，双端可用（Claude Code / Codex）
- 面向 HR 输出可读、可复用、可追溯的文档
- 新增流程可自动校验，减少手工遗漏

---

## 2. 文档分类与目录

- 表结构文档：`tables/`
- 存储过程文档：`procedures/`
- 业务规则文档：`rules/`
- 技能流程：`skills/`
- 模板：`templates/`
- 通用规范：`docs/`
- 全局索引：`index.md`

---

## 3. 新增/更新标准流程

1. 识别文档类型（table / procedure / rule）
2. 基于模板创建文档（推荐 `python3 scripts/new_doc.py ...`）
3. 补全业务内容（HR可读）
4. 更新 `index.md`
5. 运行 `python3 scripts/lint_kb.py`（或 `python3 scripts/lint_kb.py --staged`）
6. 按 `docs/RUN_PROFILE.md` 执行 commit / push

---

## 4. 内容质量要求

- 先业务后技术：上半部分给 HR，技术细节放技术参考区
- 关键规则必须给示例
- 公式尽量写成“文字+符号”
- 存储过程文档遵循 8 大模块结构

---

## 5. 元数据规范

新增文档必须使用 frontmatter，字段规范见 `docs/FRONTMATTER.md`。

---

## 6. 安全与凭据

- 禁止在仓库写入明文账号密码
- 数据库连接统一使用环境变量
- 参考：`docs/DB_ACCESS.md`

---

## 7. 自动化命令

- 创建文档：`python3 scripts/new_doc.py --type <table|procedure|rule> --name <name> [--module <module>]`
- 全量校验：`python3 scripts/lint_kb.py`
- 仅校验暂存区：`python3 scripts/lint_kb.py --staged`
- 提交前检查：`bash scripts/preflight.sh`
- 自动修复索引统计：`python3 scripts/rebuild_index.py`
- 自动重建索引区块（预览）：`python3 scripts/rebuild_index.py --rebuild-sections tables,procedures,rules --dry-run`
- 自动重建索引区块（写入）：`python3 scripts/rebuild_index.py --rebuild-sections tables,procedures,rules`
