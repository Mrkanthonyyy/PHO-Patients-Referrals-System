import MySQLdb

conn = MySQLdb.connect(host='localhost', user='root', passwd='', db='referral_system')
cur = conn.cursor(MySQLdb.cursors.DictCursor)

# List the 15 most recent referrals with skin/extremities data
cur.execute("""
    SELECT id, patient_name, created_at, skin, extremities_other, created_by
    FROM referrals
    ORDER BY created_at DESC
    LIMIT 15
""")
rows = cur.fetchall()
if not rows:
    print('No referrals found')
else:
    print('Recent referrals (most recent first):')
    for r in rows:
        print('-' * 80)
        print(f"ID: {r['id']}  Patient: {r['patient_name']}  Created: {r['created_at']}")
        print(f"  skin: {r['skin']}")
        print(f"  extremities_other: {r['extremities_other']}")
        print(f"  created_by: {r['created_by']}")

conn.close()