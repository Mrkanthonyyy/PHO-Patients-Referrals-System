import MySQLdb.cursors
import MySQLdb

# Connect to database
conn = MySQLdb.connect(
    host='localhost',
    user='root',
    password='',
    database='referral_system'
)

cur = conn.cursor(MySQLdb.cursors.DictCursor)

# Check if hospital_capacity table exists and has data
try:
    cur.execute("SELECT * FROM hospital_capacity LIMIT 10")
    rows = cur.fetchall()
    print(f"✅ hospital_capacity table has {len(rows)} records")
    for row in rows:
        print(f"  - Hospital {row.get('hospital_id')}: {row}")
except Exception as e:
    print(f"❌ Error querying hospital_capacity: {e}")

# Check hospital_list
try:
    cur.execute("SELECT id, name FROM hospital_list LIMIT 5")
    hospitals = cur.fetchall()
    print(f"\n✅ Found {len(hospitals)} hospitals:")
    for h in hospitals:
        print(f"  - {h['id']}: {h['name']}")
        
        # Check if this hospital has capacity data
        cur.execute("SELECT * FROM hospital_capacity WHERE hospital_id = %s", (h['id'],))
        cap = cur.fetchone()
        if cap:
            print(f"    ✅ Has capacity data: {cap}")
        else:
            print(f"    ❌ No capacity data")
except Exception as e:
    print(f"❌ Error querying hospitals: {e}")

cur.close()
conn.close()
