---
title: skydatasearchItemExs 数据检索扩展条件表
module: 系统模块
updated: 2026-03-05
---

# skydatasearchItemExs — 数据检索扩展条件表

## 一、表用途说明

`skydatasearchItemExs` 是 `skydatasearchItems` 的**扩展子表**，专门用于存储"扩展维度（xType='X'）"下的自定义筛选条件。

当系统内置的公司/部门/岗位/员工四种维度无法满足需求时，可以在这张表中自定义更灵活的筛选条件，例如"营业部主管"、"所有员工"、"培训预算已开启的员工"等特殊角色或状态。

> ⚠️ **关键说明**：这张表的每一行定义一个"自定义人员圈定规则"，通过 SQL 来判断当前登录用户是否符合条件（满足条件则可见对应数据）。这是实现复杂数据权限控制的核心机制。

---

## 二、字段详解

| 字段名 | 类型 | 可空 | 业务含义 | 取值规则 |
|--------|------|------|----------|----------|
| ID | int | 否 | 记录唯一编号（主键） | 系统自动分配 |
| Title | nvarchar | 是 | 扩展条件名称 | 如"营业部主管"、"所有员工"、"培训预算开启" |
| FullPath | nvarchar | 是 | 完整路径/显示名称 | 通常与 Title 相同，用于在选择列表中展示 |
| xType | char | 是 | 适用的人员类型 | `E`=针对员工；其他值参考 `skydatasearchItems.xType` |
| DataSQL | nvarchar | 是 | 判断SQL | 返回行数 > 0 表示当前用户符合该扩展条件 |
| xOrder | int | 是 | 显示顺序 | 数字越小越靠前 |
| Disabled | int | 是 | 是否禁用 | `0`=启用；`1`=禁用；`NULL`=视为启用 |
| Remark | nvarchar | 是 | 备注说明 | 开发备注 |

---

## 三、DataSQL 的工作原理

`DataSQL` 字段存储一段 SQL 语句，系统执行后判断**返回的行数是否 > 0**：
- **返回 > 0 行**：当前用户满足该扩展条件，可以看到对应数据范围
- **返回 0 行**：不满足条件，无权查看

SQL 中可以使用以下占位符（系统运行时自动替换）：

| 占位符 | 含义 |
|--------|------|
| `{U_EID}` | 当前登录用户的员工 ID |
| `{U_CPID}` | 当前登录用户所在公司的 ID |
| `{U_DPID}` | 当前登录用户所在部门的 ID |

---

## 四、实际数据示例

| ID | Title | xType | DataSQL 逻辑说明 |
|----|-------|-------|-----------------|
| 1 | 营业部主管 | E | 查询 `odepartment` 表，当前用户是否是某个营业部（DPType=1）的主管（Director字段） |
| 2 | 营业部助理 | E | 查询 `odepartment` 表，当前用户是否是某个营业部的副主管（Director2字段） |
| 4 | 所有员工 | E | 只要当前用户是员工（EID不为空），即满足条件，返回全员数据范围 |
| 5 | 培训预算开启 | E | 检查是否有针对当前用户开放的、未关闭的培训调研问卷（tSurvey表） |

**示例：营业部主管的 DataSQL**

```sql
Select Count(*) RowNum
from odepartment
Where DPType = 1          -- 类型为营业部
  And Director is not null
  And Director = {U_EID}  -- 当前用户是该部门主管
```

执行结果：若当前用户管理了至少一个营业部，返回行数 ≥ 1，则认定其具有"营业部主管"身份，可查看对应范围的数据。

---

## 五、与主表的关系

```
skydatasearchItems（类型定义）
    │
    ├── ID=1  公司(C)
    ├── ID=2  部门(D)
    ├── ID=4  岗位(J)
    ├── ID=3  员工(E)
    └── ID=5  扩展(X)  ←──关联──→  skydatasearchItemExs（自定义条件）
                                          ├── ID=1  营业部主管
                                          ├── ID=2  营业部助理
                                          ├── ID=4  所有员工
                                          └── ID=5  培训预算开启
```

当用户选择"扩展"维度时，系统从 `skydatasearchItemExs` 表中读取所有可选的自定义条件供用户勾选。

---

## 六、常见查询场景

### 查看所有启用的扩展条件

```sql
SELECT ID, Title, xType, xOrder
FROM skydatasearchItemExs
WHERE ISNULL(Disabled, 0) = 0
ORDER BY xOrder, ID
```

### 新增自定义扩展条件示例

如果需要新增"招聘负责人"这个角色的权限范围，可插入一行：

```sql
INSERT INTO skydatasearchItemExs (Title, FullPath, xType, DataSQL, xOrder, Disabled)
VALUES (
  '招聘负责人',
  '招聘负责人',
  'E',
  'Select Count(*) RowNum from eRecruitJob Where Recruiter={U_EID} And Status=1',
  10,
  0
)
```

---

## 七、注意事项

> ⚠️ **注意1**：`Disabled` 字段存在 `NULL` 值，查询时需使用 `ISNULL(Disabled, 0) = 0` 而非 `Disabled = 0`，否则 NULL 记录会被遗漏。

> ⚠️ **注意2**：`DataSQL` 中的 SQL 必须返回一列且列名建议为 `RowNum`，系统通过判断返回行数来决定是否满足条件，SQL 写法有严格格式要求。

> ⚠️ **注意3**：修改 `DataSQL` 需谨慎，错误的 SQL 可能导致某些用户数据权限异常（看到不该看的或看不到该看的数据）。

---

## 八、关联表说明

| 关联表 | 关联字段 | 说明 |
|--------|----------|------|
| `skydatasearchItems` | xType='X' 关联本表 | 主表定义"扩展"这一维度类型 |
| `odepartment` | — | 部门角色判断（如营业部主管）SQL 中用到 |
| `eemployee` | EID / {U_EID} | 员工身份验证 |
