---
title: aCard_Record 打卡记录表
module: 考勤模块
updated: 2026-03-05
---

# aCard_Record — 打卡记录表

## 一、表用途说明

`aCard_Record` 是考勤系统的**打卡原始记录表**，存储员工通过考勤机刷卡产生的所有打卡数据，也包含人工补录的打卡记录。每一行代表一次打卡行为，是考勤计算的最基础数据来源。

> ⚠️ **关键说明**：该表是"原始数据"，系统后续会对这些数据进行加工处理，生成考勤结果。若员工的考勤数据有误，通常需要追溯到这张表。

---

## 二、字段详解

| 字段名 | 类型 | 可空 | 业务含义 | 取值规则 |
|--------|------|------|----------|----------|
| ID | bigint | 否 | 记录唯一序号（主键） | 系统自动生成，不可重复 |
| SeqID | int | 是 | 顺序编号 | 同一批次导入时的序号 |
| AEID | int | 是 | 考勤员工档案ID | 关联 `aemployee` 表的主键 |
| EID | int | 是 | 员工号 | 关联 `eemployee` 表的员工编号 |
| Badge | varchar | 是 | 工号/胸牌号 | 员工工牌上的编号 |
| Name | nvarchar | 是 | 员工姓名 | 冗余存储，方便查询展示 |
| CardID | varchar | 是 | 考勤卡号 | 员工打卡卡片的唯一标识，IC卡/指纹/人脸识别的ID |
| MacID | varchar | 是 | 考勤机号 | 打卡设备的编号，标识是哪台机器采集的数据 |
| MacAddress | nvarchar | 是 | 考勤机地址/位置描述 | 如"1楼前台"、"研发楼入口" |
| Term | date | 是 | 考勤期间（自然日期） | 打卡所属的考勤自然日，格式 yyyy-MM-dd |
| xDateTime | datetime | 是 | 实际刷卡时间 | 最核心字段，精确到秒，如 2026-03-05 08:58:32 |
| InOutFlag | int | 是 | 进出方向标识 | 区分上班打卡（进）还是下班打卡（出），具体值参考考勤机配置 |
| HandFlag | int | 是 | 是否手动补卡 | `0` = 机器自动采集；`1` = HR/员工手动补录 |
| Disabled | int | 是 | 原始记录是否失效 | `0` = 有效；`1` = 已作废（如重复记录被标废） |
| Remark | nvarchar | 是 | 备注 | 补卡申请时的说明，如"忘带卡"、"设备故障" |
| aTerm | date | 是 | 考勤归属期间（调整后） | 系统按排班规则换算后的归属考勤日，可能与 Term 不同 |
| aInOutFlag | int | 是 | 调整后的进出方向 | 系统处理后重新判断的进出标识 |
| aDisabled | int | 是 | 处理后是否失效 | 系统二次处理时标记的失效状态 |
| aComment | nvarchar | 是 | 系统处理备注 | 系统自动填写的处理说明，如"跨日换算"、"重复忽略" |

---

## 三、核心字段重点说明

### xDateTime vs Term vs aTerm

这三个字段容易混淆，用一个例子说明：

> **场景**：员工夜班，排班为前一天 22:00 上班、当天 06:00 下班。
>
> - `xDateTime` = `2026-03-05 06:02:15`（实际刷卡时间，凌晨6点）
> - `Term` = `2026-03-05`（刷卡当天自然日）
> - `aTerm` = `2026-03-04`（系统判断这次打卡归属昨天的夜班，所以归属期间是3月4日）

### HandFlag — 补卡记录识别

| HandFlag 值 | 含义 |
|-------------|------|
| 0 | 正常刷卡（机器采集） |
| 1 | 手动补卡（系统录入） |

手动补卡记录通常会在 `Remark` 字段填写补卡原因。

### InOutFlag — 进出方向

考勤机会记录员工是"进"还是"出"，用于区分上下班打卡。具体编码值取决于考勤机型号配置，常见规则：
- `0` 或 `1`：进（上班打卡）
- `2` 或更大值：出（下班打卡）

建议结合考勤机说明书确认实际编码。

---

## 四、常见查询场景

### 1. 查看某员工某天的打卡记录

```sql
SELECT EID, Name, xDateTime, InOutFlag, HandFlag, Remark
FROM aCard_Record
WHERE EID = 12345
  AND Term = '2026-03-05'
  AND Disabled = 0
ORDER BY xDateTime
```

### 2. 查看某天所有补卡记录

```sql
SELECT EID, Name, xDateTime, Remark
FROM aCard_Record
WHERE Term = '2026-03-05'
  AND HandFlag = 1
  AND Disabled = 0
ORDER BY EID
```

### 3. 查看某考勤机某段时间的打卡记录

```sql
SELECT MacID, MacAddress, EID, Name, xDateTime
FROM aCard_Record
WHERE MacID = 'M001'
  AND xDateTime BETWEEN '2026-03-01 00:00:00' AND '2026-03-31 23:59:59'
  AND Disabled = 0
ORDER BY xDateTime
```

### 4. 查询员工某月缺少打卡的天数（仅有一次打卡的）

```sql
SELECT EID, Name, Term, COUNT(*) AS 打卡次数
FROM aCard_Record
WHERE EID = 12345
  AND Term >= '2026-03-01' AND Term <= '2026-03-31'
  AND Disabled = 0
GROUP BY EID, Name, Term
HAVING COUNT(*) < 2
ORDER BY Term
```

---

## 五、注意事项

> ⚠️ **注意1**：查询时务必加上 `Disabled = 0`，过滤掉已失效记录，否则会出现重复数据。

> ⚠️ **注意2**：`Term` 和 `aTerm` 含义不同，做考勤统计时应使用 `aTerm`（归属期间），而不是 `Term`（自然日期），尤其是有夜班/跨日排班的场景。

> ⚠️ **注意3**：`HandFlag = 1` 的补卡记录是人工录入的，不代表员工真的在该时间打了卡，审计时需要区别对待。

> ⚠️ **注意4**：该表数据量通常较大（每天每人可能有多条），查询时建议带上时间范围和 EID 条件，避免全表扫描。

---

## 六、关联表说明

| 关联表 | 关联字段 | 用途 |
|--------|----------|------|
| `eemployee` | `EID` | 获取员工基本信息（部门、职位等） |
| `aemployee` | `AEID` | 获取考勤档案信息（排班、考勤组等） |
