---
title: skyFlowRole — 流程角色关联表
module: 系统模块
tags: [流程, 角色, 权限]
created: 2026-03-05
updated: 2026-03-05
---

# skyFlowRole — 流程角色关联表

## 一、表说明

`skyFlowRole` 是**流程与角色的关联配置表**，记录哪些角色有权限发起某条审批流程。

通俗来说：就是一张"门票清单"，规定了哪类用户（角色）可以发起哪些审批单据（流程）。

---

## 二、表结构

| 字段名 | 数据类型 | 允许空 | 说明 |
|--------|----------|--------|------|
| ID | int | 否（主键） | 记录唯一标识，自增 |
| RoleId | int | 是 | 角色ID，关联 `skySecRole.ID` |
| FlowId | int | 是 | 流程ID，关联 `skywfFlow.ID` |

> 说明：该表只有 3 个字段，结构极简，核心就是"角色 ↔ 流程"的多对多映射关系。

---

## 三、关联关系

```
skyFlowRole
    ├── RoleId → skySecRole.ID    （角色主表，含角色名称 Title）
    └── FlowId → skywfFlow.ID     （流程主表，含流程名称 Caption）
```

| 关联表 | 关联字段 | 说明 |
|--------|----------|------|
| skySecRole | ID | 角色主表，可通过 Title 字段获取角色名称 |
| skywfFlow | ID | 流程主表，可通过 Caption 字段获取流程名称 |

---

## 四、数据示例

以下是当前库中的实际数据，共 **18 条记录**：

| ID | 角色ID | 角色名称 | 流程ID | 流程名称 |
|----|--------|----------|--------|----------|
| 496 | 6556 | 团队APP | 1402 | 新员工录用 |
| 372 | 6556 | 团队APP | 1404 | 合同续签申请 |
| 370 | 6556 | 团队APP | 1405 | 人事调动申请 |
| 374 | 6556 | 团队APP | 1406 | 离职申请 |
| 498 | 6556 | 团队APP | 1602 | 试用转正申请 |
| 500 | 6556 | 团队APP | 1713 | 加班申请 |
| 484 | 6556 | 团队APP | 2018 | 请假申请 |
| 488 | 6556 | 团队APP | 2118 | 出差申请 |
| 482 | 6556 | 团队APP | 3628 | 补卡申请 |
| 497 | 6559 | 个人APP | 1402 | 新员工录用 |
| 373 | 6559 | 个人APP | 1404 | 合同续签申请 |
| 371 | 6559 | 个人APP | 1405 | 人事调动申请 |
| 375 | 6559 | 个人APP | 1406 | 离职申请 |
| 499 | 6559 | 个人APP | 1602 | 试用转正申请 |
| 501 | 6559 | 个人APP | 1713 | 加班申请 |
| 485 | 6559 | 个人APP | 2018 | 请假申请 |
| 489 | 6559 | 个人APP | 2118 | 出差申请 |
| 483 | 6559 | 个人APP | 3628 | 补卡申请 |

> 从数据可以看出，目前有两个角色配置了流程权限：
> - **团队APP**（RoleId=6556）：适用于团队负责人等，可发起9类审批流程
> - **个人APP**（RoleId=6559）：适用于普通员工，可发起相同的9类审批流程

---

## 五、业务含义

这张表主要控制**移动端 APP 的流程入口显示**。

简单理解：
- 员工打开 APP，系统先查询该员工属于哪个角色
- 再到 `skyFlowRole` 中找出该角色对应的流程列表
- 最终决定 APP 首页显示哪些"可发起的申请"入口

```
员工登录 APP
    ↓
查询员工所属角色 (skySecRole)
    ↓
查询角色对应的流程清单 (skyFlowRole)
    ↓
显示可发起的申请入口 (skywfFlow.Caption)
```

---

## 六、常见问题

**Q1：员工在 APP 上看不到某个申请入口，是什么原因？**
> 很可能是该员工所属角色没有在 `skyFlowRole` 中配置对应的流程。需要检查：①员工所属角色是否正确；②该角色是否关联了对应流程。

**Q2：团队APP 和 个人APP 有什么区别？**
> 目前两个角色关联的流程清单完全相同（均为9类流程），区别可能在于角色成员（`skySecRoleMember`）不同——团队APP可能分配给管理层，个人APP分配给普通员工。

**Q3：新增一个流程后，为什么 APP 上没有显示？**
> 新增流程（`skywfFlow`）后，需要在 `skyFlowRole` 中添加对应角色与该流程的关联记录，APP 才会显示该入口。

---

## 📌 技术参考

### 基本信息
- 表名：`skyFlowRole`
- 记录数：18 条
- 主键：`ID`

### 常用查询

**查询某角色可发起的所有流程：**
```sql
SELECT fr.ID, sr.Title AS 角色名, wf.Caption AS 流程名
FROM skyFlowRole fr
LEFT JOIN skySecRole sr ON fr.RoleId = sr.ID
LEFT JOIN skywfFlow wf ON fr.FlowId = wf.ID
WHERE fr.RoleId = 6556   -- 替换为目标角色ID
ORDER BY wf.Caption
```

**查询某流程被哪些角色授权：**
```sql
SELECT fr.ID, sr.Title AS 角色名, wf.Caption AS 流程名
FROM skyFlowRole fr
LEFT JOIN skySecRole sr ON fr.RoleId = sr.ID
LEFT JOIN skywfFlow wf ON fr.FlowId = wf.ID
WHERE fr.FlowId = 2018   -- 替换为目标流程ID
```

**查询所有流程角色关联（完整清单）：**
```sql
SELECT fr.ID, sr.Title AS 角色名, wf.Caption AS 流程名
FROM skyFlowRole fr
LEFT JOIN skySecRole sr ON fr.RoleId = sr.ID
LEFT JOIN skywfFlow wf ON fr.FlowId = wf.ID
ORDER BY sr.Title, wf.Caption
```
