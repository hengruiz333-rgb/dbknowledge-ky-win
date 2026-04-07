---
title: skydatasearchItems 数据检索条件类型表
module: 系统模块
updated: 2026-03-05
---

# skydatasearchItems — 数据检索条件类型表

## 一、表用途说明

`skydatasearchItems` 定义了系统中**人员数据范围筛选**支持的条件类型，例如"按公司筛选"、"按部门筛选"、"按员工筛选"等。

系统在做数据权限控制、报表筛选、审批范围设置时，会读取这张表来决定"用户可以按哪些维度来圈定人员范围"。每一行代表一种筛选维度类型。

> ⚠️ **关键说明**：这张表是系统配置表，由开发人员维护，HR 通常不需要直接修改。了解这张表有助于理解系统是如何实现"按部门/公司/岗位查看数据"这类权限控制的。

---

## 二、字段详解

| 字段名 | 类型 | 可空 | 业务含义 | 取值规则 |
|--------|------|------|----------|----------|
| ID | int | 否 | 记录唯一编号（主键） | 系统自动分配 |
| Title | nvarchar | 是 | 类型名称 | 如"公司"、"部门"、"员工"、"岗位" |
| xType | char | 是 | 类型代码 | 单字母代码，见下方对照表 |
| FilterSQL | nvarchar | 是 | 检索过滤SQL | 用于搜索框模糊匹配，返回可选的组织或人员列表 |
| DataSQL | nvarchar | 是 | 数据范围SQL | 根据已选 ID 查询对应的完整信息 |
| FilterKey | varchar | 是 | 当前用户默认筛选键 | 如 `{U_CPID}` 表示用当前用户所在公司自动预填 |
| xDefault | int | 是 | 是否默认选中 | `0`=不默认；`1`=默认选中该维度 |
| xOrder | int | 是 | 显示顺序 | 数字越小越靠前显示 |
| Disabled | int | 是 | 是否禁用 | `0`=启用；`1`=禁用（不再展示该维度） |
| Remark | nvarchar | 是 | 备注说明 | 开发备注 |

---

## 三、xType 类型代码对照表

| xType | 类型名称 | 说明 |
|-------|----------|------|
| C | 公司 | 按公司维度筛选人员数据范围 |
| D | 部门 | 按部门维度筛选 |
| J | 岗位 | 按岗位维度筛选 |
| E | 员工 | 直接按员工个人筛选 |
| X | 扩展 | 自定义扩展维度，关联 `skydatasearchItemExs` 表 |

---

## 四、SQL 模板中的占位符说明

`FilterSQL` 和 `DataSQL` 字段中使用了占位符，系统运行时会自动替换：

| 占位符 | 含义 |
|--------|------|
| `{SCHVAL}` | 用户在搜索框中输入的关键词（模糊匹配用） |
| `{IDS}` | 用户已选中的 ID 列表（逗号分隔） |
| `{U_CPID}` | 当前登录用户所在公司的 ID |
| `{U_DPID}` | 当前登录用户所在部门的 ID |
| `{U_JBID}` | 当前登录用户的岗位 ID |
| `{U_EID}` | 当前登录用户的员工 ID |

**举例**：当类型为"部门"时：
- `FilterSQL` = `Select ID,Title,FullPath from skyDataDepartment Where FullPath Like {SCHVAL} Order By CPID,ID`
  → 用户在搜索框输入"技术"，系统把 `{SCHVAL}` 替换为 `'%技术%'`，查出所有名称含"技术"的部门列表供选择
- `FilterKey` = `{U_DPID}`
  → 打开筛选框时，自动预选当前用户所在部门

---

## 五、实际数据示例

| ID | Title | xType | FilterKey | xDefault | xOrder |
|----|-------|-------|-----------|----------|--------|
| 1 | 公司 | C | {U_CPID} | 0 | 1 |
| 2 | 部门 | D | {U_DPID} | 1 | 2 |
| 4 | 岗位 | J | {U_JBID} | 0 | 3 |
| 3 | 员工 | E | {U_EID} | 0 | 4 |
| 5 | 扩展 | X | （无） | 0 | 9 |

> 部门（xDefault=1）默认预选，意味着系统默认按当前用户所在部门来限定数据范围。

---

## 六、关联表说明

| 关联表 | 说明 |
|--------|------|
| `skydatasearchItemExs` | xType='X' 时，扩展维度的具体条件定义在这张子表中 |
| `skyDataCompany` | xType='C' 时，公司数据来源 |
| `skyDataDepartment` | xType='D' 时，部门数据来源 |
| `skyDataJob` | xType='J' 时，岗位数据来源 |
| `skyDataEmployee` | xType='E' 时，员工数据来源 |
