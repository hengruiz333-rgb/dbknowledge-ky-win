"""
db_helper.py - 多数据库连接工具
支持：SQL Server / MySQL / Oracle / 达梦(DM) / PostgreSQL

用法：from scripts.db_helper import get_conn
切换数据库：修改 .env 中的 DB_TYPE 即可
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

# 解决 Windows 终端 GBK 乱码，强制 stdout/stderr 使用 UTF-8
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr.encoding and sys.stderr.encoding.lower() != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8')

DEFAULT_DB_TYPE = os.getenv('DB_TYPE', 'sqlserver').lower()


# ─────────────────────────────────────────────
# 配置解析
# ─────────────────────────────────────────────

def get_db_config(db_config: dict | None = None) -> dict:
    """返回标准化数据库配置；未传时回退到环境变量"""
    cfg = db_config or {}
    return {
        'db_type': str(cfg.get('db_type') or os.getenv('DB_TYPE', 'sqlserver')).lower(),
        'db_driver': cfg.get('db_driver') or os.getenv('DB_DRIVER', 'ODBC Driver 17 for SQL Server'),
        'db_host': cfg.get('db_host') or os.getenv('DB_HOST', 'localhost'),
        'db_port': str(cfg.get('db_port') or os.getenv('DB_PORT', '1433')),
        'db_user': cfg.get('db_user') or os.getenv('DB_USER', 'sa'),
        'db_password': cfg.get('db_password') or os.getenv('DB_PASSWORD', ''),
        'db_name': cfg.get('db_name') or os.getenv('DB_NAME', ''),
    }


# ─────────────────────────────────────────────
# 连接函数
# ─────────────────────────────────────────────

def get_conn(db_config: dict | None = None):
    """根据配置返回对应的数据库连接对象"""
    cfg = get_db_config(db_config)
    db_type = cfg['db_type']
    if db_type == 'sqlserver':
        return _conn_sqlserver(cfg)
    elif db_type == 'mysql':
        return _conn_mysql(cfg)
    elif db_type == 'oracle':
        return _conn_oracle(cfg)
    elif db_type in ('dm', 'dameng', '达梦'):
        return _conn_dm(cfg)
    elif db_type in ('postgresql', 'postgres', 'pg'):
        return _conn_postgresql(cfg)
    else:
        raise ValueError(f"不支持的数据库类型：{db_type}，可选值：sqlserver / mysql / oracle / dm / postgresql")


def _conn_sqlserver(cfg: dict):
    """SQL Server 连接（需要系统安装 ODBC Driver 17/18）"""
    import pyodbc
    conn_str = (
        f"DRIVER={{{cfg['db_driver']}}};"
        f"SERVER={cfg['db_host']},{cfg['db_port']};"
        f"DATABASE={cfg['db_name']};"
        f"UID={cfg['db_user']};"
        f"PWD={cfg['db_password']};"
        "TrustServerCertificate=yes;"
    )
    return pyodbc.connect(conn_str)


def _conn_mysql(cfg: dict):
    """MySQL 连接（需要 pip install pymysql）"""
    import pymysql
    return pymysql.connect(
        host=cfg['db_host'],
        port=int(cfg['db_port']),
        user=cfg['db_user'],
        password=cfg['db_password'],
        database=cfg['db_name'],
        charset='utf8mb4',
        cursorclass=pymysql.cursors.Cursor,
    )


def _conn_oracle(cfg: dict):
    """Oracle 连接（需要 pip install oracledb，无需 Instant Client）"""
    import oracledb
    dsn = f"{cfg['db_host']}:{cfg['db_port']}/{cfg['db_name']}"
    return oracledb.connect(user=cfg['db_user'], password=cfg['db_password'], dsn=dsn)


def _conn_dm(cfg: dict):
    """达梦数据库连接（需要从达梦官网安装 dmPython 驱动）"""
    try:
        import dmPython
    except ImportError:
        raise ImportError(
            "达梦驱动未安装。请从达梦官网下载 dmPython 并安装：\n"
            "  https://www.dameng.com/list_103.html\n"
            "  安装完成后重试。"
        )
    return dmPython.connect(
        user=cfg['db_user'], password=cfg['db_password'],
        server=cfg['db_host'], port=int(cfg['db_port']), database=cfg['db_name']
    )


def _conn_postgresql(cfg: dict):
    """PostgreSQL 连接（需要 pip install psycopg2-binary）"""
    import psycopg2
    return psycopg2.connect(
        host=cfg['db_host'],
        port=int(cfg['db_port']),
        user=cfg['db_user'],
        password=cfg['db_password'],
        dbname=cfg['db_name'],
    )


# ─────────────────────────────────────────────
# SQL 适配器：不同数据库语法差异封装
# ─────────────────────────────────────────────

def _placeholder(db_type: str):
    """参数占位符：pyodbc/dmPython 用 ?，其他用 %s"""
    if db_type in ('sqlserver', 'dm', 'dameng', '达梦'):
        return '?'
    return '%s'


def sql_get_columns(table_name: str, db_type: str) -> tuple:
    """返回 (sql, params) 查询表字段结构"""
    ph = _placeholder(db_type)
    if db_type == 'oracle':
        sql = f"""
            SELECT COLUMN_NAME, DATA_TYPE, CHAR_LENGTH,
                   DATA_PRECISION, DATA_SCALE,
                   NULLABLE, DATA_DEFAULT
            FROM ALL_TAB_COLUMNS
            WHERE TABLE_NAME = UPPER({ph})
            ORDER BY COLUMN_ID
        """
    elif db_type in ('postgresql', 'postgres', 'pg'):
        sql = f"""
            SELECT column_name, data_type, character_maximum_length,
                   numeric_precision, numeric_scale,
                   is_nullable, column_default
            FROM information_schema.columns
            WHERE table_name = {ph}
            ORDER BY ordinal_position
        """
    elif db_type in ('dm', 'dameng', '达梦'):
        sql = f"""
            SELECT COLUMN_NAME, DATA_TYPE, DATA_LENGTH,
                   DATA_PRECISION, DATA_SCALE,
                   NULLABLE, DATA_DEFAULT
            FROM ALL_TAB_COLUMNS
            WHERE TABLE_NAME = UPPER({ph})
            ORDER BY COLUMN_ID
        """
    else:
        sql = f"""
            SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH,
                   NUMERIC_PRECISION, NUMERIC_SCALE,
                   IS_NULLABLE, COLUMN_DEFAULT
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = {ph}
            ORDER BY ORDINAL_POSITION
        """
    return sql, (table_name,)


def sql_get_procedure(proc_name: str, db_type: str) -> tuple:
    """返回 (sql, params) 查询存储过程代码"""
    ph = _placeholder(db_type)
    if db_type == 'sqlserver':
        sql = f"SELECT OBJECT_DEFINITION(OBJECT_ID({ph}))"
        return sql, (proc_name,)
    elif db_type == 'mysql':
        sql = f"SELECT ROUTINE_DEFINITION FROM INFORMATION_SCHEMA.ROUTINES WHERE ROUTINE_NAME = {ph}"
        return sql, (proc_name,)
    elif db_type == 'oracle':
        sql = f"SELECT TEXT FROM ALL_SOURCE WHERE NAME = UPPER({ph}) ORDER BY LINE"
        return sql, (proc_name,)
    elif db_type in ('dm', 'dameng', '达梦'):
        sql = f"SELECT OBJECT_DEFINITION(OBJECT_ID({ph}))"
        return sql, (proc_name,)
    elif db_type in ('postgresql', 'postgres', 'pg'):
        sql = f"SELECT prosrc FROM pg_proc WHERE proname = {ph}"
        return sql, (proc_name,)
    return "", (proc_name,)


def sql_get_version(db_type: str) -> str:
    """返回查询数据库版本的 SQL"""
    if db_type == 'sqlserver':
        return "SELECT @@VERSION"
    elif db_type == 'mysql':
        return "SELECT VERSION()"
    elif db_type in ('oracle', 'dm', 'dameng', '达梦'):
        return "SELECT * FROM v$version WHERE ROWNUM=1"
    elif db_type in ('postgresql', 'postgres', 'pg'):
        return "SELECT version()"
    return "SELECT 1"


# ─────────────────────────────────────────────
# 业务查询函数
# ─────────────────────────────────────────────

def get_procedure_code(proc_name: str, db_config: dict | None = None) -> str:
    """获取存储过程定义代码"""
    cfg = get_db_config(db_config)
    db_type = cfg['db_type']
    sql, params = sql_get_procedure(proc_name, db_type)
    if not sql:
        return ''
    conn = get_conn(cfg)
    cursor = conn.cursor()
    cursor.execute(sql, params)
    if db_type == 'oracle':
        rows = cursor.fetchall()
        conn.close()
        return ''.join(row[0] for row in rows if row[0])
    row = cursor.fetchone()
    conn.close()
    return row[0] if row and row[0] else ''


def get_table_columns(table_name: str, db_config: dict | None = None) -> list:
    """获取表字段结构"""
    cfg = get_db_config(db_config)
    sql, params = sql_get_columns(table_name, cfg['db_type'])
    conn = get_conn(cfg)
    cursor = conn.cursor()
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_field_translations(table_name: str, db_config: dict | None = None) -> dict:
    """获取字段业务翻译（skywinformdatacols，EHR专用，其他系统返回空字典）"""
    try:
        cfg = get_db_config(db_config)
        ph = _placeholder(cfg['db_type'])
        conn = get_conn(cfg)
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT DISTINCT c.colname, c.title
            FROM skywinformdataobjs o
            LEFT JOIN skywinformdatacols c ON o.fmid = c.fmid AND o.OBJKEY = c.OBJKEY
            WHERE o.objname = {ph} AND c.colname IS NOT NULL
        """, (table_name,))
        rows = cursor.fetchall()
        conn.close()
        return {row[0]: row[1] for row in rows}
    except Exception:
        return {}


def test_connection(db_config: dict | None = None) -> tuple[bool, str]:
    """测试数据库连接，返回 (是否成功, 信息)"""
    try:
        cfg = get_db_config(db_config)
        conn = get_conn(cfg)
        cursor = conn.cursor()
        cursor.execute(sql_get_version(cfg['db_type']))
        row = cursor.fetchone()
        version = str(row[0]).split('\n')[0] if row else '未知'
        conn.close()
        msg = f"[{cfg['db_type']}] 连接成功！{version}"
        print(msg)
        return True, version
    except Exception as e:
        msg = f"连接失败：{e}"
        print(msg)
        return False, str(e)


if __name__ == '__main__':
    ok, detail = test_connection()
    print(detail)

