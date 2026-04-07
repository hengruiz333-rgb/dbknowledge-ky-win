---
title: skywfFlowPermission — 流程发起权限配置表
module: 系统模块
tags: [流程, 权限, 审批]
created: 2026-03-06
updated: 2026-03-06
---

# skywfFlowPermission — 流程发起权限配置表

## 一、表用途说明

`skywfFlowPermission` 用于控制**谁有权发起某条审批流程**。

通俗来说：这是一张"流程准入名单"——系统打开一个审批流程前，先查这张表，判断当前登录人是否在允许范围内，不在名单里的人看不到、也发不了这条流程。

每条流程可以配置多条权限规则，规则之间是**"或"关系**（满足任意一条即可发起）。

---

## 二、字段详解

| 字段名 | 类型 | 可空 | 业务含义 | 取值规则 |
|--------|------|------|----------|----------|
| ID | int | 否（主键） | 记录唯一编号 | 系统自动分配 |
| FlowID | int | 否 | 对应的审批流程 | 关联 `skywfFlow.ID` |
| OGType | char(1) | 是 | 权限维度类型 | 见下方取值说明 |
| OGID | int | 是 | 维度对象ID | 配合 OGType 使用，如公司ID、员工ID |
| AllowOpen | int | 是 | 是否允许发起 | `1`=允许；`0`=禁止（黑名单模式） |
| RGIDs | varchar(400) | 是 | 角色ID列表 | 逗号分隔的角色ID，如 `1,101,213` |
| IncEIDs | varchar(400) | 是 | 包含的员工ID | 逗号分隔，指定特定员工可发起 |
| ExcEIDs | varchar(400) | 是 | 排除的员工ID | 逗号分隔，指定特定员工不可发起 |
| SubmitBy | int | 是 | 配置人员工ID | 记录是谁做的配置 |
| SubmitTime | datetime | 是 | 配置时间 | 记录配置时间 |
| Remark | nvarchar(400) | 是 | 备注说明 | 开发/管理备注 |

---

## 三、OGType 权限维度说明

`OGType` 决定了这条权限规则是针对哪个维度来圈定人员范围：

| OGType 值 | 含义 | OGID 的意义 | 示例场景 |
|-----------|------|-------------|----------|
| `NULL`（空） | 按角色名单控制 | 无意义（通常为 NULL） | RGIDs 填写角色ID，所有拥有该角色的员工均可发起 |
| `C` | 按公司范围控制 | 公司ID（`ocompany.ID`） | 指定某家公司的员工可发起；OGID=-1 表示所有公司 |
| `E` | 按具体员工控制 | 员工ID（`eemployee.EID`） | 精确指定某个员工可发起 |
| `X` | 按扩展条件控制 | 扩展条件ID（`skydatasearchItemExs.ID`） | 如"所有员工"、"营业部主管"等自定义规则 |

> ⚠️ **关键规则**：`AllowOpen=1` 表示允许，`AllowOpen=0` 表示禁止。同一流程可能同时存在允许规则和禁止规则，禁止规则优先级更高。

---

## 四、两种权限配置模式

### 模式一：角色名单模式（OGType 为空）

通过 `RGIDs` 字段填写角色ID列表，拥有这些角色的员工可以发起流程。

```
FlowID=1404, OGType=NULL, RGIDs='1,101,213,216,217,102,122,215'
→ 含义：合同续签申请，拥有角色 1/101/213/216/217/102/122/215 之一的员工可发起
```

### 模式二：范围白名单模式（OGType 有值）

通过 `OGType + OGID` 指定某个范围（公司/员工/扩展条件），该范围内的人允许发起。

```
FlowID=2018, OGType='C', OGID=8, AllowOpen=1
→ 含义：请假申请，ID=8 的公司员工允许发起

FlowID=2018, OGType='X', OGID=4, AllowOpen=1
→ 含义：请假申请，满足扩展条件4（"所有员工"）的人允许发起

FlowID=1404, OGType='C', OGID=-1, AllowOpen=1
→ 含义：合同续签申请，所有公司（-1=全部）的员工允许发起
```

---

## 五、实际数据示例

当前库共 **45 条记录**，以下是典型示例：

### 常见流程权限配置

| 流程名称 | 权限类型 | 说明 |
|----------|----------|------|
| 新员工录用 | 角色名单 | 角色 1,213,216,217,102,122,215 |
| 合同续签申请 | 角色名单 + 全公司白名单 | 角色名单控制基础权限，-1 公司白名单开放全公司 |
| 请假申请 | 角色名单 + 指定公司 + 扩展条件 | 多规则叠加，满足任意一条即可发起 |
| 加班申请 | 角色名单 + 指定公司 + 扩展条件 | 同上 |
| 补卡申请 | 角色名单 + 指定公司 + 扩展条件 | 同上 |

### 多规则叠加示例（请假申请 FlowID=2018）

| ID | OGType | OGID | AllowOpen | RGIDs | 含义 |
|----|--------|------|-----------|-------|------|
| 10 | NULL | NULL | 0 | 1,213,216,217,102,122,215,101 | 角色名单（禁止角色之外的人） |
| 16 | C | 8 | 1 | NULL | 公司ID=8 的员工允许发起 |
| 33 | C | 60 | 1 | NULL | 公司ID=60 的员工允许发起 |
| 102 | X | 4 | 1 | NULL | 满足扩展条件4（所有员工）的人允许发起 |

---

## 六、与关联表的关系

```
skywfFlowPermission
    ├── FlowID     → skywfFlow.ID          （流程主表，含流程名 Caption）
    ├── OGType='C' → ocompany.ID           （公司范围控制）
    ├── OGType='E' → eemployee.EID         （精确员工控制）
    ├── OGType='X' → skydatasearchItemExs.ID（扩展条件控制）
    └── RGIDs      → skySecRole.ID         （角色名单控制）

skywfFlowPermissionPaths（视图/明细表）
    → 存储展开后的权限路径（OGTypeTitle、FullPath），
      是 skywfFlowPermission 的可读化展示版本
```

---

## 七、常见问题

**Q1：员工发不了某条审批流程，可能是什么原因？**
> 该员工不满足 `skywfFlowPermission` 中该流程的任何允许规则。需检查：①员工所属角色是否在 RGIDs 名单内；②员工所在公司是否在白名单内；③是否满足扩展条件（X类型规则）。

**Q2：AllowOpen=0 是什么意思？**
> 表示"黑名单"模式，即满足该规则的人**不允许**发起。通常用于先定义一个"基础角色名单"，再通过 AllowOpen=1 的规则开放给更广的范围。

**Q3：OGID=-1 是什么含义？**
> `-1` 是特殊值，代表"全部"。当 OGType='C'、OGID=-1 时，表示所有公司的员工均适用该规则。

**Q4：RGIDs 和 OGType 同时有值时怎么判断？**
> 实际数据中，两者通常不同时出现：有 RGIDs 的行 OGType 一般为空，有 OGType 的行 RGIDs 一般为空。两类规则各自独立判断，满足任意一条即可。

---

## 📌 技术参考

### 基本信息
- 表名：`skywfFlowPermission`
- 记录数：45 条
- 主键：`ID`
- 配套表：`skywfFlowPermissionPaths`（权限路径明细，可读化版本）

### 常用查询

**查询某流程的所有权限规则：**
```sql
SELECT p.ID, wf.Caption AS 流程名,
       p.OGType, p.OGID, p.AllowOpen,
       p.RGIDs, p.IncEIDs, p.ExcEIDs
FROM skywfFlowPermission p
LEFT JOIN skywfFlow wf ON p.FlowID = wf.ID
WHERE p.FlowID = 2018   -- 替换为目标流程ID
ORDER BY p.ID
```

**查询所有流程权限概览（含流程名）：**
```sql
SELECT p.ID, wf.Caption AS 流程名,
       CASE p.OGType
           WHEN 'C' THEN '按公司'
           WHEN 'E' THEN '按员工'
           WHEN 'X' THEN '按扩展条件'
           ELSE '按角色名单'
       END AS 权限维度,
       p.AllowOpen, p.RGIDs
FROM skywfFlowPermission p
LEFT JOIN skywfFlow wf ON p.FlowID = wf.ID
ORDER BY p.FlowID, p.ID
```

**新增一条扩展条件权限（X类型）：**
```sql
INSERT INTO skywfFlowPermission (FlowID, OGType, OGID, AllowOpen, SubmitBy, SubmitTime)
VALUES (
    2018,           -- 流程ID（请假申请）
    'X',            -- 扩展条件类型
    4,              -- 扩展条件ID（如：所有员工）
    1,              -- 允许发起
    1,              -- 配置人员工ID
    GETDATE()
)
```
