#!/usr/bin/env python3
"""
Migration script to add discharge_method column to hospital_incoming_referrals table
"""
import MySQLdb
import sys

# Database connection parameters - adjust as needed
DB_HOST = 'localhost'
DB_USER = 'root'
DB_PASSWORD = ''  # Update with your password if needed
DB_NAME = 'referral_system'  # Database name from app.py config

try:
    # Connect to database
    conn = MySQLdb.connect(
        host=DB_HOST,
        user=DB_USER,
        passwd=DB_PASSWORD,
        db=DB_NAME
    )
    cursor = conn.cursor()
    
    print("✓ Connected to database:", DB_NAME)
    
    # Add discharge_method column to hospital_incoming_referrals
    alter_query = """
    ALTER TABLE hospital_incoming_referrals 
    ADD COLUMN IF NOT EXISTS discharge_method LONGTEXT NULL DEFAULT NULL 
    COMMENT 'JSON data with discharge plan (medicine, exercise, treatment, health_teaching, opd, diagnosis)'
    """
    
    try:
        cursor.execute(alter_query)
        conn.commit()
        print("✓ Added discharge_method column to hospital_incoming_referrals table")
    except MySQLdb.Error as e:
        if "already exists" in str(e):
            print("✓ Column discharge_method already exists")
        else:
            raise
    
    # Verify column was added
    verify_query = "SHOW COLUMNS FROM hospital_incoming_referrals WHERE Field = 'discharge_method'"
    cursor.execute(verify_query)
    if cursor.fetchone():
        print("✓ Verification successful: discharge_method column exists")
    else:
        print("✗ Column verification failed")
        sys.exit(1)
    
    cursor.close()
    conn.close()
    print("\n✓ Migration completed successfully!")
    
except MySQLdb.Error as e:
    print(f"✗ Database error: {e}")
    sys.exit(1)
except Exception as e:
    print(f"✗ Error: {e}")
    sys.exit(1)
