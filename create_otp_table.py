#!/usr/bin/env python3
"""
Quick script to create the password_reset_otp table
Run this once to setup the table for OTP password reset feature
"""

import MySQLdb

# Database connection details - MATCH YOUR app.py CONFIG
DB_HOST = 'localhost'
DB_USER = 'root'
DB_PASSWORD = ''
DB_NAME = 'referral_system'

try:
    # Connect to database
    connection = MySQLdb.connect(
        host=DB_HOST,
        user=DB_USER,
        passwd=DB_PASSWORD,
        db=DB_NAME
    )
    
    cursor = connection.cursor()
    
    # Create the table
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS password_reset_otp (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        email VARCHAR(255) NOT NULL,
        otp_code VARCHAR(6) NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        expires_at TIMESTAMP NULL,
        is_verified BOOLEAN DEFAULT FALSE,
        FOREIGN KEY (user_id) REFERENCES users(id),
        INDEX (email),
        INDEX (otp_code)
    )
    """
    
    cursor.execute(create_table_sql)
    connection.commit()
    
    print("✅ SUCCESS! Table 'password_reset_otp' created successfully!")
    print("\nTable details:")
    
    # Show table info
    cursor.execute("DESC password_reset_otp")
    columns = cursor.fetchall()
    for col in columns:
        print(f"  - {col[0]}: {col[1]}")
    
    cursor.close()
    connection.close()
    
except Exception as e:
    print(f"❌ ERROR: {e}")
    print(f"\nTroubleshooting:")
    print(f"  - Check database host: {DB_HOST}")
    print(f"  - Check database user: {DB_USER}")
    print(f"  - Check database name: {DB_NAME}")
    print(f"  - Make sure MySQL is running")
