import MySQLdb
import datetime

# Connect to the database
db = MySQLdb.connect(
    host='localhost',
    user='root',
    passwd='',
    db='referral_system'
)

cursor = db.cursor()

try:
    print("Checking referrals table structure...")
    cursor.execute("DESCRIBE referrals")
    columns = cursor.fetchall()
    
    print("\nColumn names in referrals table:")
    for col in columns:
        print(f"  {col[0]} ({col[1]})")
        
except Exception as e:
    print(f"✗ Error: {e}")
finally:
    cursor.close()
    db.close()
