#!/usr/bin/env python3
import MySQLdb
import MySQLdb.cursors
import json

# Database connection (adjust as needed)
conn = MySQLdb.connect(
    host='localhost',
    user='root',
    passwd='',
    db='referral_system'
)

cur = conn.cursor(MySQLdb.cursors.DictCursor)

# Check recent discharged patients
print("=" * 80)
print("CHECKING RECENT DISCHARGED PATIENTS IN referrals TABLE")
print("=" * 80)

cur.execute("""
    SELECT id, patient_name, discharge_method, discharged_at
    FROM referrals
    WHERE discharged_at IS NOT NULL
    ORDER BY discharged_at DESC
    LIMIT 5
""")

results = cur.fetchall()
for row in results:
    print(f"\nPatient: {row['patient_name']}")
    print(f"  Referral ID: {row['id']}")
    print(f"  Discharged At: {row['discharged_at']}")
    print(f"  Discharge Method (RAW): {row['discharge_method']}")
    if row['discharge_method']:
        try:
            dm = json.loads(row['discharge_method'])
            print(f"  Discharge Method (PARSED): {json.dumps(dm, indent=2)}")
        except:
            print(f"  ERROR: Could not parse discharge_method as JSON")

# Check hospital_incoming_referrals
print("\n" + "=" * 80)
print("CHECKING HOSPITAL_INCOMING_REFERRALS TABLE")
print("=" * 80)

cur.execute("""
    SELECT hir.referral_id, r.patient_name, hir.discharge_method, hir.discharged_at, hir.hospital_id
    FROM hospital_incoming_referrals hir
    JOIN referrals r ON hir.referral_id = r.id
    WHERE hir.discharged_at IS NOT NULL
    ORDER BY hir.discharged_at DESC
    LIMIT 5
""")

results = cur.fetchall()
for row in results:
    print(f"\nPatient: {row['patient_name']}")
    print(f"  Referral ID: {row['referral_id']}")
    print(f"  Hospital ID: {row['hospital_id']}")
    print(f"  Discharged At: {row['discharged_at']}")
    print(f"  Discharge Method (RAW): {row['discharge_method']}")
    if row['discharge_method']:
        try:
            dm = json.loads(row['discharge_method'])
            print(f"  Discharge Method (PARSED): {json.dumps(dm, indent=2)}")
        except:
            print(f"  ERROR: Could not parse discharge_method as JSON")

# Check RHU's discharged patients
print("\n" + "=" * 80)
print("CHECKING RHU'S DISCHARGED PATIENTS")
print("=" * 80)

cur.execute("""
    SELECT r.id, r.patient_name, r.discharge_method, r.discharged_at, r.rhu_id
    FROM referrals r
    WHERE r.discharged_at IS NOT NULL AND r.rhu_id IS NOT NULL
    ORDER BY r.discharged_at DESC
    LIMIT 5
""")

results = cur.fetchall()
if not results:
    print("No discharged patients assigned to RHU yet")
else:
    for row in results:
        print(f"\nPatient: {row['patient_name']}")
        print(f"  Referral ID: {row['id']}")
        print(f"  RHU ID: {row['rhu_id']}")
        print(f"  Discharged At: {row['discharged_at']}")
        print(f"  Discharge Method (RAW): {row['discharge_method']}")
        if row['discharge_method']:
            try:
                dm = json.loads(row['discharge_method'])
                print(f"  Discharge Method (PARSED): {json.dumps(dm, indent=2)}")
            except:
                print(f"  ERROR: Could not parse discharge_method as JSON")

cur.close()
conn.close()
print("\n" + "=" * 80)
