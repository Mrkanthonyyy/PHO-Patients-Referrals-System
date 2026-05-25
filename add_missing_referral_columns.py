#!/usr/bin/env python3
"""
Add missing columns to referrals table for enhanced view modal display.
These columns are needed to store the "other" values for dropdown selections.
"""

import MySQLdb
from MySQLdb.cursors import DictCursor

# Database connection
conn = MySQLdb.connect(
    host='localhost',
    user='root',
    password='',
    database='referral_system'
)

cur = conn.cursor()

# List of columns to add
columns_to_add = [
    ("suffix_other", "VARCHAR(100) NULL"),
    ("education_other", "VARCHAR(100) NULL"),
    ("occupation_other", "VARCHAR(100) NULL"),
    ("extremities_other", "VARCHAR(255) NULL"),
    ("loc_other", "VARCHAR(255) NULL"),
    ("recommendation_other", "TEXT NULL"),
    ("setup_required_other", "VARCHAR(100) NULL"),
    ("urgent_case_other", "VARCHAR(100) NULL"),
    ("other_insurance_other", "VARCHAR(100) NULL"),
    ("philhealth_id", "VARCHAR(50) NULL"),
    ("philhealth_status", "VARCHAR(50) NULL"),
    ("referred_by", "VARCHAR(100) NULL"),
    ("icd_code", "VARCHAR(50) NULL"),
]

added_columns = []
already_exist = []

for col_name, col_type in columns_to_add:
    try:
        sql = f"ALTER TABLE referrals ADD COLUMN {col_name} {col_type}"
        cur.execute(sql)
        added_columns.append(col_name)
        print(f"✓ Added column: {col_name}")
    except MySQLdb.OperationalError as e:
        if "Duplicate column" in str(e):
            already_exist.append(col_name)
            print(f"⚠ Column already exists: {col_name}")
        else:
            print(f"✗ Error adding {col_name}: {e}")

conn.commit()
cur.close()
conn.close()

# Summary
print("\n" + "="*50)
print("MIGRATION SUMMARY")
print("="*50)
print(f"✓ Columns added: {len(added_columns)}")
for col in added_columns:
    print(f"  - {col}")
    
if already_exist:
    print(f"\n⚠ Columns already exist: {len(already_exist)}")
    for col in already_exist:
        print(f"  - {col}")

print("\n✓ Migration completed successfully!")
