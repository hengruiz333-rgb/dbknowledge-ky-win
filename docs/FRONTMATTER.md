# Frontmatter 规范（仅约束新文档）

> 范围：`tables/`、`procedures/`、`rules/` 下的**新增**文档。历史存量文档先不强制改造。

---

## 必填字段

```yaml
---
id: kb-<type>-<object>
type: table|procedure|rule
module: <模块名称>
object: <数据库对象名或规则名>
status: draft|reviewed|published|deprecated
version: v1.0
updated_at: YYYY-MM-DD
source: <来源说明>
---
```

字段说明：
- `id`：文档唯一标识，建议稳定不变
- `type`：文档类型（`table` / `procedure` / `rule`）
- `module`：所属模块（如：员工模块、考勤管理）
- `object`：表名 / 过程名 / 规则名
- `status`：文档状态
- `version`：文档版本，新增建议从 `v1.0` 起
- `updated_at`：最近更新日期（格式 `YYYY-MM-DD`）
- `source`：来源，如 `db:hrmv9`、`manual`、`analysis`

---

## 示例

### 表文档

```yaml
---
id: kb-table-eemployee
type: table
module: 员工模块
object: eemployee
status: published
version: v1.0
updated_at: 2026-02-07
source: db:hrmv9
---
```

### 存储过程文档

```yaml
---
id: kb-procedure-asp_month_calc
type: procedure
module: 考勤管理
object: aSP_Month_Calc
status: reviewed
version: v1.2
updated_at: 2026-02-07
source: db:hrmv9
---
```

### 业务规则文档

```yaml
---
id: kb-rule-annual-leave
type: rule
module: 考勤模块
object: 年假计算规则
status: draft
version: v1.0
updated_at: 2026-02-07
source: manual
---
```
