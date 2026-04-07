# EHR 数据库知识库 — 总索引

> 最后更新：2026-03-06（新增 skywfFlowPermission）

---

## 表结构文档 (`tables/`)

### 员工模块

| 表名 | 说明 | 文档 |
|------|------|------|
| eemployee | 员工基本信息表 | [查看](tables/员工模块/eemployee.md) |

### 考勤模块

| 表名 | 说明 | 文档 |
|------|------|------|
| aemployee | 考勤员工档案表 | [查看](tables/考勤模块/aemployee.md) |
| aplan_range | 考勤日历明细表 | [查看](tables/考勤模块/aplan_range.md) |
| aCard_Record | 打卡记录表 | [查看](tables/考勤模块/aCard_Record.md) |

### 系统模块

| 表名 | 说明 | 文档 |
|------|------|------|
| skyWinToolParameters | 系统工具参数表 | [查看](tables/系统模块/skyWinToolParameters.md) |
| skyWinTools | 系统工具表 | [查看](tables/系统模块/skyWinTools.md) |
| skyWindow | 系统窗口表 | [查看](tables/系统模块/skyWindow.md) |
| skydatasearchItems | 数据检索条件类型表 | [查看](tables/系统模块/skydatasearchItems.md) |
| skydatasearchItemExs | 数据检索扩展条件表 | [查看](tables/系统模块/skydatasearchItemExs.md) |
| skyFlowRole | 流程角色关联表 | [查看](tables/系统模块/skyFlowRole.md) |
| skywfFlowPermission | 流程发起权限配置表 | [查看](tables/系统模块/skywfFlowPermission.md) |

---

## 存储过程文档 (`procedures/`)

### 员工管理

| 存储过程 | 说明 | 文档 |
|----------|------|------|
| eSP_StaffStart | 员工入职处理主流程 | [查看](procedures/员工管理/eSP_StaffStart.md) |
| eSP_AttendPayStaff | 入职考勤薪资福利开启（含上海不考勤规则） | [查看](procedures/员工管理/eSP_AttendPayStaff.md) |

---

## 业务规则文档 (`rules/`)

> 暂无文档，待补充。

---

## 维护规范 (`docs/`)

- [运行策略 RUN_PROFILE](docs/RUN_PROFILE.md)
- [数据库访问规范 DB_ACCESS](docs/DB_ACCESS.md)
- [文档前置规范 FRONTMATTER](docs/FRONTMATTER.md)
- [操作手册 PLAYBOOK](docs/PLAYBOOK.md)
| aCard_Record | --- | [表结构](tables/其他/aCard_Record.md) |
