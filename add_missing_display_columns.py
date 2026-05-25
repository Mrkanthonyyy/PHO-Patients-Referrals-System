import MySQLdb
from MySQLdb import Error

# Database connection
try:
    conn = MySQLdb.connect(
        host='localhost',
        user='root',
        password='',
        database='referral_system'
    )
    
    cur = conn.cursor()
    
    # List of columns to add with their definitions
    columns_to_add = [
        ('extremities_other', 'TEXT NULL'),
        ('recommendation_other', 'TEXT NULL'),
        ('setup_required_other', 'TEXT NULL'),
    ]
    
    for column_name, column_def in columns_to_add:
        try:
            cur.execute(f"ALTER TABLE referrals ADD COLUMN {column_name} {column_def}")
            print(f"✓ Added column: {column_name}")
        except Error as e:
            if 'Duplicate' in str(e):
                print(f"✓ Column already exists: {column_name}")
            else:
                print(f"✗ Error adding {column_name}: {e}")
    
    conn.commit()
    cur.close()
    conn.close()
    print("\nDatabase columns check completed!")
    
except Error as e:
    print(f"Error connecting to database: {e}")
