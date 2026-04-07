# 数据库访问（本地配置）

> 目标：避免在仓库中出现明文账号密码，同时让 Claude Code 与 Codex 都能用同一套方式连接。

---

## 约定：使用环境变量

统一读取以下环境变量：

- `DB_HOST` — 数据库服务器地址
- `DB_PORT` — 端口（默认 `1433`）
- `DB_USER` — 登录用户名
- `DB_PASSWORD` — 密码
- `DB_NAME` — 数据库名（默认 `hrmv9`）
- `DB_DRIVER` — ODBC 驱动名（默认 `ODBC Driver 17 for SQL Server`）
- `DB_SCHEMA` — Schema（默认 `dbo`）

---

## 示例：Python（pyodbc）

```python
import os
import pyodbc

host     = os.getenv('DB_HOST', '127.0.0.1')
port     = os.getenv('DB_PORT', '1433')
user     = os.getenv('DB_USER')
password = os.getenv('DB_PASSWORD')
database = os.getenv('DB_NAME', 'hrmv9')
driver   = os.getenv('DB_DRIVER', 'ODBC Driver 17 for SQL Server')

conn_str = (
    f"DRIVER={{{driver}}};"
    f"SERVER={host},{port};"
    f"DATABASE={database};"
    f"UID={user};"
    f"PWD={password};"
    "TrustServerCertificate=yes;"
)
conn   = pyodbc.connect(conn_str)
cursor = conn.cursor()
```

### 查询示例

```python
# 查看表结构
cursor.execute("""
SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = '表名'
ORDER BY ORDINAL_POSITION
""")
rows = cursor.fetchall()
for row in rows:
    print(row)

conn.close()
```

### 查询存储过程代码

```python
cursor.execute("""
SELECT OBJECT_DEFINITION(OBJECT_ID('存储过程名'))
""")
row = cursor.fetchone()
print(row[0])
conn.close()
```

### 查询字段翻译（skywinformdatacols）

```python
cursor.execute("""
SELECT DISTINCT c.colname, c.title
FROM skywinformdataobjs o
LEFT JOIN skywinformdatacols c ON o.fmid = c.fmid AND o.OBJKEY = c.OBJKEY
WHERE o.objname = '表名' AND c.colname IS NOT NULL
""")
rows = cursor.fetchall()
for row in rows:
    print(row)
conn.close()
```

> SQL Server 统一使用 Unicode，无需切换编码。

---

## .env 示例（不要提交到 Git）

```bash
DB_HOST=127.0.0.1
DB_PORT=1433
DB_USER=sa
DB_PASSWORD=***
DB_NAME=hrmv9
DB_DRIVER=ODBC Driver 17 for SQL Server
DB_SCHEMA=dbo
```

---

## 常用辅助函数（可复制到脚本）

```python
import os
import pyodbc

def get_conn():
    conn_str = (
        f"DRIVER={{{os.getenv('DB_DRIVER', 'ODBC Driver 17 for SQL Server')}}};"
        f"SERVER={os.getenv('DB_HOST', '127.0.0.1')},{os.getenv('DB_PORT', '1433')};"
        f"DATABASE={os.getenv('DB_NAME', 'hrmv9')};"
        f"UID={os.getenv('DB_USER')};"
        f"PWD={os.getenv('DB_PASSWORD')};"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str)
```
