---
id: tbl-skyWinTools
type: table
module: 系统模块
object: skyWinTools
status: 已完成
updated_at: 2026-03-02
---

# skyWinTools — 窗体工具按钮配置表

## 一、功能概述

存储系统中所有窗口的**业务按钮（工具栏按钮）配置**，包括每个按钮的名称、归属窗口、点击时触发的 SQL 或存储过程、显示/隐藏/禁用条件等。

---

## 二、业务说明

每个 HR 操作窗口（如入职、合同、考勤）右上角或工具栏上的按钮，都在本表中有一条对应记录。

按钮点击时的核心逻辑通过三个 SQL 字段驱动：

```
点击前执行（SQLBeforeClick）→ 点击时执行（SQLWhenClick）→ 点击后执行（SQLAfterClick）
```

> ⚠️ **关键规则**：`SQLWhenClick` 是最重要的字段，通常直接调用存储过程，例如：
> `eSP_ContractCheck ({[B1].[ID]},100127,{U_URID})`

---

## 三、字段说明

### 核心关联字段

| 字段名 | 中文名 | 类型 | 说明 |
|--------|--------|------|------|
| ID | 编号 | int | 按钮唯一编号（主键） |
| WIND | 窗口编号 | int | 关联 `skyWindow.ID`，表示按钮属于哪个窗口 |
| FMID | 窗体编号 | int | 关联 `skyWinForms.ID`，按钮所在的窗体 |
| TBID | TBID | int | 工具栏 ID |
| TBKey | 工具标识 | varchar(20) | 按钮唯一标识键，如 `TB600086` |

### 显示与名称

| 字段名 | 中文名 | 类型 | 说明 |
|--------|--------|------|------|
| Title | 标题 | nvarchar(200) | 按钮显示名称，如"确认"、"取消"、"入职生效" |
| IMGID | 图标 | varchar(100) | 按钮图标标识 |
| Style | 显示类型 | int | 按钮样式类型 |
| HIDDEN | 隐藏 | int | 1=隐藏，0=显示 |
| DISABLED | 失效 | int | 1=禁用，0=可用 |
| xOrder | 排序 | int | 按钮在工具栏中的排列顺序 |

### 业务执行 SQL（最重要）

| 字段名 | 中文名 | 类型 | 说明 |
|--------|--------|------|------|
| SQLBeforeClick | 点击前执行 | nvarchar(400) | 点击按钮之前先执行的 SQL，通常做校验 |
| SQLWhenClick | 点击时执行 | nvarchar(400) | **核心字段**，点击时调用的存储过程或 SQL |
| SQLAfterClick | 点击后执行 | nvarchar(400) | 执行完成后的后续操作，如刷新数据 |

### 动态控制

| 字段名 | 中文名 | 类型 | 说明 |
|--------|--------|------|------|
| sqlhidden | 动态隐藏条件 | nvarchar(800) | SQL 返回非空时隐藏按钮 |
| DisabledCol | BS禁用按钮列 | varchar(50) | 根据某列值决定是否禁用 |
| EnabledColKey | EnabledColKey | varchar(40) | 启用条件列 |
| SQLDISABLED | SQLDisabled | int | 动态禁用条件 |

### 弹出与联动

| 字段名 | 中文名 | 类型 | 说明 |
|--------|--------|------|------|
| POPWIND | 弹出窗口/输入数据源 | int | 关联弹出窗口 ID |
| ISPOPUP | BS弹出框方式 | int | 是否以弹出框形式展示 |
| MULTISELECT | 多选 | int | 是否支持多行选中操作 |
| ROWCLICK | 右键菜单 | int | 1=作为右键菜单项显示 |
| ONCECLICK | 只点击一次 | int | 1=防重复点击 |
| xRefresh | 刷新方式 | int | 点击后的刷新策略 |
| AUTOALIGN | 自动排列控件 | int | 自动排列参数输入控件 |
| linktool | 自定义按钮位置 | int | 关联到另一个工具按钮 |
| linkcol | 关联到字段 | varchar(50) | 关联的字段名 |
| FORM | 工具类型 | int | 按钮的功能类型分类 |
| TAG | 标记 | nvarchar(20) | 自定义标签 |
| SYSTEM | 系统 | int | 1=系统内置按钮，0=自定义按钮 |
| Remark | 备注 | nvarchar(200) | 备注说明 |
| BARSTYLE | 工具自定颜色 | varchar(30) | 按钮颜色样式 |
| ColCntOnLab_Para | - | decimal | 参数面板列数控制 |
| JBType | - | int | 按钮类型扩展 |
| exconfigs | - | nvarchar(1000) | 扩展配置 JSON |
| BtnDetail | - | nvarchar(1000) | 按钮详细配置 |

---

## 四、查询示例

### 查找某窗口的所有按钮及对应存储过程

```sql
SELECT
    w.Title    AS 窗口名称,
    t.Title    AS 按钮名称,
    t.SQLBeforeClick AS 点击前SQL,
    t.SQLWhenClick   AS 点击执行SQL,
    t.SQLAfterClick  AS 点击后SQL,
    t.xOrder   AS 排序
FROM skyWindow w
LEFT JOIN skyWinTools t ON t.WIND = w.ID
WHERE w.Title LIKE '%入职%'
ORDER BY t.xOrder
```

### 根据存储过程名反查按钮

```sql
SELECT
    w.Title AS 窗口名称,
    t.Title AS 按钮名称,
    t.SQLWhenClick
FROM skyWinTools t
LEFT JOIN skyWindow w ON w.ID = t.WIND
WHERE t.SQLWhenClick LIKE '%存储过程名%'
```

---

## 五、关联关系

```
skyWindow (窗口)
    └── skyWinTools (按钮)  WIND = skyWindow.ID
            └── skyWinToolParameters (按钮参数)  TBID = skyWinTools.ID
            └── SQLWhenClick → 调用存储过程
```

---

## 六、常见问题

**Q：怎么找某个业务操作对应的存储过程？**
A：在 `skyWinTools` 表中查 `SQLWhenClick` 字段，按钮点击时调用的存储过程名就在里面，格式一般是 `存储过程名 (参数1, 参数2, ...)`。

**Q：按钮为什么有时候是灰色不可点？**
A：由 `DISABLED`、`DisabledCol` 或 `sqlhidden` 字段控制，系统根据当前数据状态动态判断按钮是否可用。

**Q：WIND 和 FMID 有什么区别？**
A：`WIND` 是外层窗口（整个操作界面），`FMID` 是窗口内的某个具体窗体（如主表单、明细表单），一个窗口可以包含多个窗体。
