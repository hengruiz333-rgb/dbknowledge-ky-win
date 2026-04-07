---
id: tbl-skyWindow
type: table
module: 系统模块
object: skyWindow
status: 已完成
updated_at: 2026-03-02
---

# skyWindow — 系统窗口定义表

## 一、功能概述

存储系统中所有**操作窗口的定义**，每条记录对应一个 HR 业务操作界面（如入职窗口、合同管理、考勤查询等）。

---

## 二、业务说明

HR 在系统中打开的每一个操作界面，都对应本表的一条记录。窗口是整个业务操作的外壳容器，里面包含窗体（表单）和工具按钮。

层级关系：
```
skyWindow（窗口）
    ├── skyWinTools（工具按钮）
    └── skyWinForms（窗体/表单）
```

---

## 三、字段说明

### 核心标识

| 字段名 | 类型 | 说明 |
|--------|------|------|
| ID | int | 窗口唯一编号（主键），其他表通过 WIND 引用 |
| Title | nvarchar(40) | 窗口名称，如"员工入职"、"合同管理" |
| Form | int | 关联的主窗体编号 |
| TPID | int | 窗口模板 ID |

### 执行脚本

| 字段名 | 类型 | 说明 |
|--------|------|------|
| SQLBeforeOpen | nvarchar(400) | 窗口打开前执行的 SQL，常用于权限校验或数据初始化 |
| SQLAfterClose | nvarchar(400) | 窗口关闭后执行的 SQL |
| SQLHidden | varchar(400) | 动态隐藏条件，SQL 返回非空时隐藏该窗口入口 |

### 布局与样式

| 字段名 | 类型 | 说明 |
|--------|------|------|
| ToolAlign | int | 工具栏位置（上/下/左/右） |
| TabAlign | int | 标签页位置 |
| xLeft | int | 窗口左边距 |
| xTop | int | 窗口顶边距 |
| xWidth | int | 窗口宽度 |
| xHeight | int | 窗口高度 |
| BorderStyle | int | 边框样式 |
| Style | int | 窗口风格类型 |
| Styles | nvarchar(2000) | 扩展样式配置 |
| IMGID | int | 窗口图标 |
| CSID | int | 颜色方案 ID |
| ColCntOnLab_Para | decimal | 参数面板列数 |

### 导航与收藏

| 字段名 | 类型 | 说明 |
|--------|------|------|
| xOrder | int | 菜单中的排列顺序 |
| Favorite | int | 是否可加入收藏夹 |
| WinPage | varchar(2000) | 自定义页面路径（Web 模式） |
| DefaultFMKey | varchar(40) | 默认激活的窗体 Key |
| FMKEYSSTATUS | varchar(100) | 各窗体的显示状态 |
| AppWinAutoAlign | int | 移动端自动适应布局 |

### 控制

| 字段名 | 类型 | 说明 |
|--------|------|------|
| System | int | 1=系统内置窗口，0=自定义窗口 |
| Disabled | int | 1=已停用 |
| Remark | nvarchar(800) | 备注 |
| customform | nvarchar(MAX) | 自定义扩展表单配置 |
| Tag | nvarchar(1000) | 标签标记 |

---

## 四、查询示例

### 查找所有入职相关窗口

```sql
SELECT ID, Title, SQLBeforeOpen, Remark
FROM skyWindow
WHERE Title LIKE '%入职%' OR Title LIKE '%onboard%'
ORDER BY xOrder
```

### 查某窗口下的所有按钮和对应存储过程

```sql
SELECT
    w.ID       AS 窗口ID,
    w.Title    AS 窗口名称,
    t.Title    AS 按钮名称,
    t.SQLWhenClick AS 触发存储过程,
    t.xOrder   AS 按钮排序
FROM skyWindow w
LEFT JOIN skyWinTools t ON t.WIND = w.ID
WHERE w.ID = 120003   -- 替换为目标窗口ID
ORDER BY t.xOrder
```

---

## 五、关联关系

```
skyWindow
    ├── ID → skyWinTools.WIND（按钮挂载）
    ├── ID → skyWinForms.WIND（窗体挂载）
    └── Form → skyWinForms.ID（主窗体）
```
