import MySQLdb

try:
    conn = MySQLdb.connect(host='localhost', user='root', passwd='', db='referral_system')
    cur = conn.cursor()
    
    # Check for history and allergies columns
    cur.execute("SHOW COLUMNS FROM referrals")
    columns = cur.fetchall()
    
    col_names = [col[0] for col in columns]
    
    print("Checking required columns:")
    print(f"allergies: {'✓ EXISTS' if 'allergies' in col_names else '✗ MISSING'}")
    print(f"family_history: {'✓ EXISTS' if 'family_history' in col_names else '✗ MISSING'}")
    print(f"past_medical_history: {'✓ EXISTS' if 'past_medical_history' in col_names else '✗ MISSING'}")
    print(f"history_illness: {'✓ EXISTS' if 'history_illness' in col_names else '✗ MISSING'}")
    
    conn.close()
except Exception as e:
    print(f'Error: {e}')
