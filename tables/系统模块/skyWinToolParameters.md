---
id: tbl-skyWinToolParameters
type: table
module: 系统模块
object: skyWinToolParameters
status: 已完成
updated_at: 2026-03-02
---

# skyWinToolParameters — 按钮参数配置表

## 一、功能概述

存储业务按钮（`skyWinTools`）的**弹出参数输入项配置**。当用户点击某个业务按钮时，如果需要先填写参数（如选择日期、输入原因、选择部门等），这些参数项就定义在本表中。

---

## 二、业务说明

部分业务按钮点击后会弹出一个参数录入面板，让 HR 填写必要信息后再执行操作。

**举例**：点击"入职生效"按钮 → 弹出参数面板 → HR 填写"生效日期"、"试用期月数" → 点击确认 → 执行存储过程。

本表记录的就是这个参数面板里每一个输入项的配置。

---

## 三、字段说明

### 核心关联

| 字段名 | 类型 | 说明 |
|--------|------|------|
| ID | int | 参数项唯一编号（主键） |
| TBID | int | 关联 `skyWinTools.ID`，表示属于哪个按钮 |
| Title | nvarchar(40) | 参数项标签名称，如"生效日期"、"备注" |
| PMKey | nvarchar(20) | 参数键名，传入存储过程时用的变量名 |

### 数据类型与来源

| 字段名 | 类型 | 说明 |
|--------|------|------|
| DTID | int | 数据类型 ID（文本/日期/数字/下拉等） |
| NFID | nvarchar(20) | 数字格式 ID |
| RSID | int | 数据来源 ID（关联 `skyWinRowSources`，用于下拉选项） |
| RSTran | int | 数据来源是否需要翻译 |
| RSValid | int | 数据来源是否校验有效性 |
| RSource | varchar(200) | 数据来源标识 |
| RenderType | varchar(100) | 渲染类型（输入框/日期选择器/下拉框等） |

### 默认值与校验

| 字段名 | 类型 | 说明 |
|--------|------|------|
| xValue | nvarchar(400) | 参数默认值，支持动态 SQL |
| SQLVal | nvarchar(400) | 动态计算参数值的 SQL |
| SQLValMax | nvarchar(400) | 参数最大值的 SQL |
| SQLValMin | nvarchar(400) | 参数最小值的 SQL |
| xNotNull | int | 1=必填，0=选填 |
| SQLREQUIRED | nvarchar(800) | 动态必填条件 SQL |
| SQLLOCKED | nvarchar(800) | 动态锁定条件 SQL |
| Locked | int | 1=只读锁定 |
| SQLAFTERINPUT | nvarchar(400) | 输入完成后触发的 SQL（联动刷新） |

### 布局控制

| 字段名 | 类型 | 说明 |
|--------|------|------|
| Align | int | 标签对齐方式 |
| xTop | int | 控件顶部位置 |
| xLeft | int | 控件左侧位置 |
| xHeight | int | 控件高度 |
| xWidth | int | 控件宽度 |
| xWidthLbl | int | 标签宽度 |
| xRow | int | 所在行号 |
| xCol | int | 所在列号 |
| xRows | int | 占几行 |
| xCols | int | 占几列 |
| xLblCol | int | 标签列位置 |
| xOrder | int | 排列顺序 |

### 显示控制

| 字段名 | 类型 | 说明 |
|--------|------|------|
| Hidden | int | 1=隐藏 |
| SQLHIDDEN | varchar(2000) | 动态隐藏条件 SQL |
| MultiSelect | int | 1=支持多选 |
| xRefresh | smallint | 输入后刷新方式 |
| System | int | 1=系统内置参数 |
| DPID | int | 依赖参数 ID |
| Remark | nvarchar(200) | 备注 |

---

## 四、查询示例

### 查某按钮的所有参数项

```sql
SELECT
    t.Title    AS 按钮名称,
    t.SQLWhenClick AS 触发存储过程,
    p.Title    AS 参数名称,
    p.PMKey    AS 参数键名,
    p.xNotNull AS 是否必填,
    p.xValue   AS 默认值,
    p.xOrder   AS 排序
FROM skyWinTools t
LEFT JOIN skyWinToolParameters p ON p.TBID = t.ID
WHERE t.ID = 600086  -- 替换为目标按钮ID
ORDER BY p.xOrder
```

### 从窗口名称一路追溯到参数

```sql
SELECT
    w.Title    AS 窗口名称,
    t.Title    AS 按钮名称,
    t.SQLWhenClick AS 存储过程,
    p.Title    AS 参数项,
    p.PMKey    AS 参数键,
    p.xNotNull AS 必填
FROM skyWindow w
JOIN skyWinTools t ON t.WIND = w.ID
LEFT JOIN skyWinToolParameters p ON p.TBID = t.ID
WHERE w.Title LIKE '%入职%'
ORDER BY t.xOrder, p.xOrder
```

---

## 五、关联关系

```
skyWindow（窗口）
    └── skyWinTools（按钮）  WIND = skyWindow.ID
            └── skyWinToolParameters（参数项）  TBID = skyWinTools.ID
                    └── RSID → skyWinRowSources（下拉选项来源）
```
