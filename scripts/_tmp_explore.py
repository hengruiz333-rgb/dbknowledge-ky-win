import sys
sys.path.insert(0, 'e:/dbknowledge-ky-wind')
from scripts.db_helper import get_conn

conn = get_conn()
cursor = conn.cursor()

# 1. 获取存储过程代码
print("=== eSP_StaffStart 代码 ===")
cursor.execute("SELECT OBJECT_DEFINITION(OBJECT_ID('eSP_StaffStart'))")
row = cursor.fetchone()
print(row[0] if row else "未找到")

conn.close()
