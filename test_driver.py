import MySQLdb

# Database connection
db = MySQLdb.connect(
    host="localhost",
    user="root",
    passwd="",
    db="pho_patient_referral_system"
)

cur = db.cursor(MySQLdb.cursors.DictCursor)

# Check all drivers
print("=== ALL DRIVERS ===")
cur.execute("SELECT id, email, first_name, last_name FROM users WHERE role = 'driver'")
drivers = cur.fetchall()
for driver in drivers:
    print(f"Driver ID: {driver['id']}, Name: {driver['first_name']} {driver['last_name']}, Email: {driver['email']}")

print("\n=== ALL ASSIGNMENTS ===")
cur.execute("SELECT * FROM driver_assignments WHERE status != 'completed' ORDER BY assigned_at DESC")
assignments = cur.fetchall()
for assignment in assignments:
    print(f"Assignment ID: {assignment['id']}, Driver ID: {assignment['driver_id']}, Patient: {assignment['patient_name']}, Status: {assignment['status']}")

print("\n=== CHECKING EACH DRIVER'S ASSIGNMENTS ===")
for driver in drivers:
    driver_id = driver['id']
    cur.execute("SELECT COUNT(*) as count FROM driver_assignments WHERE driver_id = %s AND status != 'completed'", (driver_id,))
    count = cur.fetchone()
    print(f"Driver {driver_id} ({driver['first_name']} {driver['last_name']}): {count['count']} active assignments")
    
    if count['count'] > 0:
        cur.execute("""
            SELECT da.*, h.name as hospital_name
            FROM driver_assignments da
            LEFT JOIN hospital_list h ON da.hospital_id = h.id
            WHERE da.driver_id = %s AND da.status != 'completed'
            ORDER BY da.assigned_at DESC
            LIMIT 1
        """, (driver_id,))
        assignment = cur.fetchone()
        print(f"  Latest assignment: {assignment}")

cur.close()
db.close()
