"""
CLEANUP DUPLICATE REFERRALS
============================
This script removes duplicate entries from hospital_incoming_referrals.
It keeps only the entry where hospital_id matches referrals.hospital_id.
"""

import MySQLdb

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'db': 'referral_system'
}

def cleanup_duplicates():
    try:
        conn = MySQLdb.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        print("=" * 70)
        print("CLEANUP DUPLICATE REFERRALS")
        print("=" * 70)
        
        # Step 1: Count total entries before cleanup
        cursor.execute("SELECT COUNT(*) FROM hospital_incoming_referrals")
        before_total = cursor.fetchone()[0]
        print(f"\n[INFO] Total entries before cleanup: {before_total}")
        
        # Step 2: Find duplicates
        cursor.execute("""
            SELECT referral_id, COUNT(DISTINCT hospital_id) as count
            FROM hospital_incoming_referrals
            GROUP BY referral_id
            HAVING COUNT(DISTINCT hospital_id) > 1
        """)
        duplicates = cursor.fetchall()
        print(f"[INFO] Found {len(duplicates)} referrals with duplicates")
        
        if len(duplicates) == 0:
            print("\n[OK] No duplicates found! Database is clean.\n")
            cursor.close()
            conn.close()
            return
        
        # Step 3: Delete entries where hospital_id doesn't match referrals.hospital_id
        print("\n[INFO] Removing duplicate entries...")
        print("[INFO] Keeping only entries where hospital_id matches referrals.hospital_id")
        
        cursor.execute("""
            DELETE hir FROM hospital_incoming_referrals hir
            LEFT JOIN referrals r ON hir.referral_id = r.id
            WHERE r.hospital_id IS NOT NULL 
              AND hir.hospital_id != r.hospital_id
        """)
        deleted_count = cursor.rowcount
        print(f"[OK] Deleted {deleted_count} mismatched entries")
        
        # Step 4: For referrals with no hospital_id set, keep only the first entry
        cursor.execute("""
            DELETE hir FROM hospital_incoming_referrals hir
            INNER JOIN referrals r ON hir.referral_id = r.id
            WHERE r.hospital_id IS NULL
              AND hir.id NOT IN (
                  SELECT * FROM (
                      SELECT MIN(hir2.id)
                      FROM hospital_incoming_referrals hir2
                      INNER JOIN referrals r2 ON hir2.referral_id = r2.id
                      WHERE r2.hospital_id IS NULL
                      GROUP BY hir2.referral_id
                  ) as keep_ids
              )
        """)
        deleted_unassigned = cursor.rowcount
        print(f"[OK] Deleted {deleted_unassigned} duplicate unassigned entries")
        
        conn.commit()
        
        # Step 5: Verify cleanup
        cursor.execute("SELECT COUNT(*) FROM hospital_incoming_referrals")
        after_total = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT COUNT(*) FROM (
                SELECT referral_id
                FROM hospital_incoming_referrals
                GROUP BY referral_id
                HAVING COUNT(DISTINCT hospital_id) > 1
            ) as still_duplicates
        """)
        remaining_duplicates = cursor.fetchone()[0]
        
        print(f"\n[INFO] Total entries after cleanup: {after_total}")
        print(f"[INFO] Entries removed: {before_total - after_total}")
        print(f"[INFO] Remaining duplicates: {remaining_duplicates}")
        
        if remaining_duplicates == 0:
            print("\n" + "=" * 70)
            print("[SUCCESS] CLEANUP COMPLETE!")
            print("=" * 70)
            print("\nEach referral is now assigned to only ONE hospital.")
            print("Test by logging in to different hospital accounts.\n")
        else:
            print("\n[WARNING] Some duplicates still remain. Manual review needed.\n")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    cleanup_duplicates()
