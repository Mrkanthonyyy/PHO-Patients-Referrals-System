"""
CLEANUP SCRIPT: Remove Cross-Hospital Referral Visibility
==========================================================
This script removes referrals from hospital_incoming_referrals table
that were automatically added to ALL hospitals by the old code.

Run this ONCE to clean up existing data.
"""

import MySQLdb

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'db': 'referral_system'
}

def cleanup_hospital_referrals():
    """Remove RHU referrals that were added to all hospitals"""
    try:
        # Connect to database
        conn = MySQLdb.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        print("=" * 60)
        print("CLEANUP: Hospital Incoming Referrals")
        print("=" * 60)
        
        # Step 1: Count records before cleanup
        cursor.execute("""
            SELECT COUNT(*) FROM hospital_incoming_referrals hir
            INNER JOIN referrals r ON hir.referral_id = r.id
            INNER JOIN users u ON r.created_by = u.id
            WHERE u.role = 'rhu' AND r.hospital_id IS NULL
        """)
        before_count = cursor.fetchone()[0]
        print(f"\n[OK] Found {before_count} RHU referrals assigned to all hospitals")
        
        if before_count == 0:
            print("\n[OK] No cleanup needed! Database is already clean.")
            cursor.close()
            conn.close()
            return
        
        # Step 2: Show sample records that will be deleted
        print("\n[OK] Sample records to be deleted:")
        cursor.execute("""
            SELECT 
                hir.id,
                hir.hospital_id,
                hir.referral_id,
                r.patient_name,
                u.role as creator_role
            FROM hospital_incoming_referrals hir
            INNER JOIN referrals r ON hir.referral_id = r.id
            INNER JOIN users u ON r.created_by = u.id
            WHERE u.role = 'rhu' AND r.hospital_id IS NULL
            LIMIT 5
        """)
        samples = cursor.fetchall()
        for sample in samples:
            print(f"  - ID: {sample[0]}, Hospital: {sample[1]}, Referral: {sample[2]}, Patient: {sample[3]}")
        
        # Step 3: Confirm deletion
        print(f"\n[WARNING] This will DELETE {before_count} records from hospital_incoming_referrals")
        confirm = input("Continue? (yes/no): ").strip().lower()
        
        if confirm != 'yes':
            print("\n[CANCELLED] Cleanup cancelled by user")
            cursor.close()
            conn.close()
            return
        
        # Step 4: Delete the records
        print("\n[OK] Deleting records...")
        cursor.execute("""
            DELETE hir FROM hospital_incoming_referrals hir
            INNER JOIN referrals r ON hir.referral_id = r.id
            INNER JOIN users u ON r.created_by = u.id
            WHERE u.role = 'rhu' AND r.hospital_id IS NULL
        """)
        deleted_count = cursor.rowcount
        conn.commit()
        
        print(f"[OK] Deleted {deleted_count} records")
        
        # Step 5: Verify cleanup
        cursor.execute("""
            SELECT COUNT(*) FROM hospital_incoming_referrals hir
            INNER JOIN referrals r ON hir.referral_id = r.id
            INNER JOIN users u ON r.created_by = u.id
            WHERE u.role = 'rhu' AND r.hospital_id IS NULL
        """)
        after_count = cursor.fetchone()[0]
        
        print(f"\n[OK] Remaining RHU referrals in all hospitals: {after_count}")
        
        # Step 6: Show remaining records
        cursor.execute("""
            SELECT COUNT(*) FROM hospital_incoming_referrals
        """)
        total_remaining = cursor.fetchone()[0]
        print(f"[OK] Total referrals in hospital_incoming_referrals: {total_remaining}")
        
        print("\n" + "=" * 60)
        print("[OK] CLEANUP COMPLETE!")
        print("=" * 60)
        print("\nNow each hospital will only see referrals assigned to them.")
        print("Test by logging in to different hospital accounts.\n")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"\n[ERROR] {e}")
        print("\nMake sure:")
        print("  1. MySQL is running")
        print("  2. Database credentials are correct")
        print("  3. Database 'referral_system' exists")

if __name__ == "__main__":
    cleanup_hospital_referrals()
