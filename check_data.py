import MySQLdb

try:
    conn = MySQLdb.connect(host='localhost', user='root', passwd='', db='referral_system')
    cur = conn.cursor()
    
    # Check first referral's data
    cur.execute("""
        SELECT id, patient_name, allergies, family_history, past_medical_history, history_illness
        FROM referrals
        LIMIT 5
    """)
    
    rows = cur.fetchall()
    print("Sample referral data:")
    print("=" * 80)
    for i, row in enumerate(rows, 1):
        print(f"\nReferral {i}:")
        print(f"  ID: {row[0]}")
        print(f"  Patient: {row[1]}")
        print(f"  Allergies: {row[2] or '(NULL/EMPTY)'}")
        print(f"  Family History: {row[3] or '(NULL/EMPTY)'}")
        print(f"  Past Medical History: {row[4] or '(NULL/EMPTY)'}")
        print(f"  History of Illness: {row[5] or '(NULL/EMPTY)'}")
    
    conn.close()
except Exception as e:
    print(f'Error: {e}')
