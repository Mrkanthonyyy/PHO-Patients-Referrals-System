import MySQLdb

conn = MySQLdb.connect(host='localhost', user='root', password='', database='referral_system')
cur = conn.cursor()

# Check the table create statement
cur.execute("SHOW CREATE TABLE referrals")
result = cur.fetchone()
create_sql = result[1]

# Find lines related to urgent_case
lines = create_sql.split('\n')
for i, line in enumerate(lines):
    if 'urgent_case' in line.lower() or 'constraint' in line.lower() and i > 0 and 'urgent_case' in lines[i-1].lower():
        print(line)

print("\n--- Check constraints ---")
cur.execute("""
    SELECT CONSTRAINT_NAME, CHECK_CLAUSE 
    FROM INFORMATION_SCHEMA.CHECK_CONSTRAINTS 
    WHERE CONSTRAINT_SCHEMA = 'referral_system'
""")
constraints = cur.fetchall()
for name, clause in constraints:
    if 'urgent' in name.lower():
        print(f"Constraint: {name}")
        print(f"Clause: {clause}")

conn.close()
