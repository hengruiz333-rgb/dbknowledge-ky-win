"""
query.py - 通用数据库查询工具
用法：
  python scripts/query.py --sql "SELECT TOP 3 * FROM skyWindow"
  python scripts/query.py --proc eSP_StaffStart
  python scripts/query.py --columns skyWinTools
  python scripts/query.py --trans skyWinTools
  python scripts/query.py --windows 入职
  python scripts/query.py --buttons 120002
  python scripts/query.py --sp-from-window 入职
  python scripts/query.py --test
"""
import sys
import argparse
sys.path.insert(0, 'e:/dbknowledge-ky-wind')
from scripts.db_helper import get_conn, get_procedure_code, get_table_columns, get_field_translations, test_connection


def run_sql(sql: str):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute(sql)
    if cursor.description:
        cols = [d[0] for d in cursor.description]
        print('\t'.join(cols))
        print('-' * 80)
        for row in cursor.fetchall():
            print('\t'.join(str(v) if v is not None else '' for v in row))
    conn.close()


def show_proc(name: str):
    code = get_procedure_code(name)
    if code:
        print(code)
    else:
        print(f"未找到存储过程：{name}")


def show_columns(table: str):
    rows = get_table_columns(table)
    if not rows:
        print(f"未找到表：{table}")
        return
    print(f"{'字段名':<30} {'类型':<20} {'最大长度':<10} {'可空'}")
    print('-' * 80)
    for r in rows:
        col, dtype, maxlen, prec, scale, nullable, default = r
        length = str(maxlen) if maxlen else (f"{prec},{scale}" if prec else '-')
        print(f"{col:<30} {dtype:<20} {length:<10} {nullable}")


def show_trans(table: str):
    d = get_field_translations(table)
    if not d:
        print(f"未找到 {table} 的字段翻译")
        return
    print(f"{'字段名':<30} 中文名称")
    print('-' * 50)
    for k, v in d.items():
        print(f"{k:<30} {v}")


def find_windows(keyword: str):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT ID, Title, Remark
        FROM skyWindow
        WHERE Title LIKE ?
        ORDER BY ID
    """, f'%{keyword}%')
    rows = cursor.fetchall()
    conn.close()
    if not rows:
        print(f"未找到包含'{keyword}'的窗口")
        return
    print(f"{'窗口ID':<10} {'窗口名称':<30} 备注")
    print('-' * 70)
    for r in rows:
        print(f"{r[0]:<10} {str(r[1]):<30} {r[2] or ''}")


def find_buttons(window_id: int):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            t.ID        AS 按钮ID,
            t.Title     AS 按钮名称,
            t.SQLWhenClick AS 存储过程调用,
            t.xOrder    AS 排序
        FROM skyWinTools t
        WHERE t.WIND = ?
          AND t.SQLWhenClick IS NOT NULL
        ORDER BY t.xOrder
    """, window_id)
    rows = cursor.fetchall()
    conn.close()
    if not rows:
        print(f"窗口 {window_id} 下没有找到绑定存储过程的按钮")
        return
    print(f"{'按钮ID':<10} {'按钮名称':<20} {'排序':<6} 存储过程调用")
    print('-' * 90)
    for r in rows:
        print(f"{r[0]:<10} {str(r[1]):<20} {r[3]:<6} {r[2]}")


def sp_from_window(keyword: str):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            w.ID        AS 窗口ID,
            w.Title     AS 窗口名称,
            t.Title     AS 按钮名称,
            t.SQLWhenClick AS 存储过程调用,
            t.xOrder    AS 排序
        FROM skyWindow w
        LEFT JOIN skyWinTools t ON t.WIND = w.ID
        WHERE w.Title LIKE ?
          AND t.SQLWhenClick IS NOT NULL
        ORDER BY w.ID, t.xOrder
    """, f'%{keyword}%')
    rows = cursor.fetchall()
    conn.close()
    if not rows:
        print(f"未找到与'{keyword}'相关的按钮/存储过程")
        return
    print(f"{'窗口ID':<8} {'窗口名称':<20} {'按钮名称':<20} {'排序':<4} 存储过程调用")
    print('-' * 100)
    for r in rows:
        print(f"{r[0]:<8} {str(r[1]):<20} {str(r[2]):<20} {r[4]:<4} {r[3]}")


def main():
    parser = argparse.ArgumentParser(description="EHR 数据库通用查询工具")
    parser.add_argument('--sql',            help='执行任意 SQL 语句')
    parser.add_argument('--proc',           help='查看存储过程代码，如 eSP_StaffStart')
    parser.add_argument('--columns',        help='查看表字段结构，如 skyWinTools')
    parser.add_argument('--trans',          help='查看表字段翻译，如 skyWinTools')
    parser.add_argument('--windows',        help='按关键词查找窗口，如 入职')
    parser.add_argument('--buttons',        type=int, help='查某窗口ID下的所有按钮，如 120002')
    parser.add_argument('--sp-from-window', help='从窗口名直接查存储过程，如 入职')
    parser.add_argument('--test',           action='store_true', help='测试数据库连接')
    args = parser.parse_args()

    if args.test:
        test_connection()
    elif args.sql:
        run_sql(args.sql)
    elif args.proc:
        show_proc(args.proc)
    elif args.columns:
        show_columns(args.columns)
    elif args.trans:
        show_trans(args.trans)
    elif args.windows:
        find_windows(args.windows)
    elif args.buttons is not None:
        find_buttons(args.buttons)
    elif args.sp_from_window:
        sp_from_window(args.sp_from_window)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
