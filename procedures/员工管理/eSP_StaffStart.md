---
id: proc-eSP_StaffStart
type: procedure
module: 员工管理
object: eSP_StaffStart
status: 已完成
updated_at: 2026-03-02
---

# eSP_StaffStart — 员工入职生效

## 一、功能概述

执行**员工入职生效**操作，将待入职暂存记录正式转为在职员工，同步完成员工档案建立、账号开通、薪资初始化、劳动合同创建、背景信息迁移等全流程。

---

## 二、使用前提

在执行入职生效之前，必须满足以下条件：

> ⚠️ **关键前提**：HR 需先完成"**入职确认**"操作（`eSP_StaffCheck`），将数据状态置为已确认，否则系统会拒绝执行生效。

| 前提条件 | 说明 |
|----------|------|
| 已选择员工 | 必须选中至少一名待入职员工 |
| 数据已确认 | `eStaff_Register.Initialized = 1`（已通过确认操作） |
| 预检通过 | 调用 `eSP_StaffCheckSub` 校验入职信息完整性 |

---

## 三、核算流程

```
开始
  │
  ▼
【前置校验】
  ├─ 是否选择了员工？→ 否 → 返回错误码 970065
  ├─ 数据是否已确认？→ 否 → 返回错误码 910020
  └─ 调用 eSP_StaffCheckSub 做入职预检 → 不通过 → 返回错误码
  │
  ▼（开启事务，失败自动回滚）
  │
  ├─ 第1步：更新待入职表状态 → eStaff_Register.Status = 1（正式）
  │
  ├─ 第2步：写入员工主档 → INSERT INTO eemployee（EID 自动生成）
  │           └─ eemployee 的 INSERT 触发器同步创建 eDetails、ePhoto 等
  │
  ├─ 第3步：同步员工详细信息 → UPDATE eDetails（学历/籍贯/联系方式等）
  │
  ├─ 第4步：薪资初始化 → 填充临时表 #SkyPayMaster → 调用 eSP_AttendPayStaff
  │
  ├─ 第5步：创建劳动合同记录
  │           ├─ INSERT INTO eContract_register（合同待办）
  │           └─ INSERT INTO eContract_All（合同历史，状态直接置为已完成）
  │
  ├─ 第6步：迁移背景信息（6类）
  │           ├─ 家庭信息 eBG_Family_Register → eBG_Family
  │           ├─ 工作经历 eBG_Working_Register → eBG_Working
  │           ├─ 教育经历 eBG_Education_Register → eBG_Education
  │           ├─ 语言能力 eBG_Language_Register → eBG_Language
  │           ├─ 资格证书 eBG_Certificate_Register → eBG_Certificate
  │           └─ 培训经历 eBG_Training_Register → eBG_Training
  │
  ├─ 第7步：开通系统账号
  │           ├─ Merge INTO skySecUser（存在则更新，不存在则新建）
  │           └─ INSERT INTO skySecUserMaker（账号变更记录）
  │
  ├─ 第8步：写入员工历史档案 → INSERT INTO eEmployee_all（生效日期至 9999-12-31）
  │
  └─ 第9步：归档 & 清理
              ├─ INSERT INTO estaff_all（入职申请归档）
              └─ DELETE estaff_register（清除待入职暂存记录）
  │
  ▼
成功：返回 0
失败：回滚事务，返回 -1，并输出错误详情
```

---

## 四、涉及的核心数据表

### 读取/操作的临时表

| 表名 | 操作 | 说明 |
|------|------|------|
| `eStaff_Register` | 读取 & 删除 | 待入职暂存表（入职申请数据） |
| `#eStaff_Register` | 创建临时表 | 当次操作的员工数据快照 |
| `#SkyPayMaster` | 创建临时表 | 薪资初始化数据传递 |

### 写入的正式表

| 表名 | 说明 |
|------|------|
| `eemployee` | ⭐ 员工主档（核心，EID 在此生成） |
| `eDetails` | 员工详细个人信息（学历/籍贯/联系方式等） |
| `eContract_register` | 劳动合同待办 |
| `eContract_All` | 劳动合同历史 |
| `eBG_Family` | 家庭成员信息 |
| `eBG_Working` | 工作经历 |
| `eBG_Education` | 教育经历 |
| `eBG_Language` | 语言能力 |
| `eBG_Certificate` | 资格/证书 |
| `eBG_Training` | 培训经历 |
| `skySecUser` | 系统用户账号 |
| `skySecUserMaker` | 系统账号变更记录 |
| `eEmployee_all` | 员工信息历史档案 |
| `estaff_all` | 入职申请归档 |

### 清理的暂存表（迁移后删除）

| 表名 | 说明 |
|------|------|
| `eBG_Family_Register` | 家庭信息暂存 |
| `eBG_Working_Register` | 工作经历暂存 |
| `eBG_Education_Register` | 教育经历暂存 |
| `eBG_Language_Register` | 语言能力暂存 |
| `eBG_Certificate_Register` | 证书暂存 |
| `eBG_Training_Register` | 培训经历暂存 |

---

## 五、结果字段说明

生效完成后，各表状态变化如下：

| 字段/表 | 变化 | 说明 |
|---------|------|------|
| `eStaff_Register` | 记录被删除 | 待入职记录清空，说明已生效 |
| `eemployee.EID` | 新生成 | 员工正式 ID，全系统通用 |
| `eemployee.Status` | 置为 1 | 员工状态：在职 |
| `eemployee.JobBeginDate` | 等于 JoinDate | 任职开始日期 = 入职日期 |
| `eContract_register` | 新增一条 | 劳动合同类型 61（入职合同） |
| `skySecUser.status` | 置为 0（正常） | 账号激活可登录 |
| `eEmployee_all.ToDate` | 9999-12-31 | 当前在职记录，无结束日期 |

---

## 六、常见问题

**Q：点击"入职生效"后提示"数据还未确认"是什么原因？**
> A：需要先点击"**确认**"按钮（调用 `eSP_StaffCheck`），将入职申请状态置为已确认，才能执行生效。

**Q：入职生效后员工工号是什么时候生成的？**
> A：工号（Badge）在入职申请时就已分配，生效时直接使用。员工的内部 ID（EID）是在写入 `eemployee` 时由数据库自动生成的主键。

**Q：入职生效失败会不会只保存了一半数据？**
> A：不会。本存储过程使用了完整的数据库事务（`Begin Tran / Commit / Rollback`），任何一步失败都会自动回滚全部操作，不会出现数据不一致的情况。

**Q：系统账号是马上就能登录吗？**
> A：是的，入职生效时会通过 `Merge Into skySecUser` 立即激活账号，员工当天即可用工号登录系统。

**Q：入职生效后还能撤回吗？**
> A：不能通过本存储过程撤回。入职申请已从 `eStaff_Register` 迁移到 `estaff_all`（归档表），如需处理需走离职或其他专项流程。

---

## 七、版本更新记录

| 版本号 | 日期 | 开发人 | 变更说明 |
|--------|------|--------|----------|
| 9.00.012 | 2021-11-09 | zhoujj | 新用户数据写入 SkySecUserMaker 时同步 SkySecUser |
| 9.01.003 | 2021-12-16 | handan | 加入薪资实际税前应发，完善单位薪资常项逻辑 |
| 9.02.001 | 2022-06-15 | zhoujj | 处理毕业院校校名字段 |
| 9.02.003 | 2022-07-20 | handan | 修复联系人地址较大时创建 BUG |
| 9.02.003 | 2022-07-25 | zhoujj | ID 改为字符串输入，增加工号为空校验 |
| 9.02.004 | 2022-08-18 | handan | 入职/恢复入职/单一入职查询条件统一为 in(2,3) |
| 9.02.005 | 2022-10-18 | DHC | eSP_EventStart 和 esp_RefEmployee_all 变化适配 |
| 9.02.005 | 2022-12-01 | zhoujj | 创建账号时加入 Initialized=1，避免重复更新权限 |
| 9.02.004 | 2022-12-26 | handan | 职级职等关键字调用，劳同信息初始状态调整 |
| 9.04.002 | 2023-02-01 | DHC | esp_RefEmployee_all_PD 变化适配 |
| 9.04.003 | 2023-05-30 | dinghc | evw_ReprotToPath 拼写修复 |
| 9.06.002 | 2023-03-01 | handan | 注释 v8 权限创建逻辑 |
| 9.06.002 | 2023-03-20 | dinghc | 补漏劳同合同删除记标，合同数量置为 1 |
| 9.06.005 | 2023-09-20 | dinghc | 增加账号 maker 字段与账号一致性 |
| 9.06.005 | 2024-09-26 | dinghc | 增加干部字段 |
| 2412 | 2024-12-04 | dinghc | 背景信息迁移逻辑新增（6类） |
| 2503 | 2025-03-03 | dinghc | 账号改用 Merge Into，增加开窗口控制 |

---

## 📌 技术参考（HR 可忽略）

### 输入参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| `@ID` | varchar(max) | 逗号分隔的待入职记录 ID，如 `'1001,1002,1003'` |
| `@FMID` | int | 操作窗体编号（102548 或 102549，对应不同入职窗体） |
| `@URID` | int | 操作人用户 ID |
| `@RetVal` | nvarchar(50) OUTPUT | 返回值：0=成功，970065=未选员工，910020=数据未确认，-1=执行异常 |

### 调用的子存储过程

| 存储过程 | 用途 |
|----------|------|
| `eSP_StaffCheckSub` | 入职信息预检（工号/必填项等） |
| `eSP_AttendPayStaff` | 薪资数据初始化 |

### 按钮调用示例（来自 skyWinTools）

```
eSP_StaffStart({[E1].[ID]}, 102548, {U_URID})
```
