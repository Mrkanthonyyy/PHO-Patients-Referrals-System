import MySQLdb
import re

conn = MySQLdb.connect(host='localhost', user='root', password='', database='referral_system')
cur = conn.cursor()

cur.execute("SHOW CREATE TABLE referrals")
create_sql = cur.fetchone()[1]

# Find all CHECK constraints
constraints = re.findall(r'`(\w+)`[^)]*CHECK \((.*?)\)', create_sql)
print("CHECK constraints:")
for col, clause in constraints:
    print(f"  {col}: {clause}")

conn.close()
