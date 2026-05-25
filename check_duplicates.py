"""
CHECK DUPLICATE REFERRALS IN HOSPITAL_INCOMING_REFERRALS
=========================================================
This script checks if there are duplicate entries where the same
referral_id appears in multiple hospitals.
"""

import MySQLdb

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'db': 'referral_system'
}

def check_duplicates():
    try:
        conn = MySQLdb.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        print("=" * 70)
        print("CHECKING FOR DUPLICATE REFERRALS")
        print("=" * 70)
        
        # Find referrals that appear in multiple hospitals
        cursor.execute("""
            SELECT 
                referral_id,
                COUNT(DISTINCT hospital_id) as hospital_count,
                GROUP_CONCAT(DISTINCT hospital_id ORDER BY hospital_id) as hospital_ids
            FROM hospital_incoming_referrals
            GROUP BY referral_id
            HAVING COUNT(DISTINCT hospital_id) > 1
            ORDER BY hospital_count DESC
        """)
        
        duplicates = cursor.fetchall()
        
        if not duplicates:
            print("\n[OK] No duplicate referrals found!")
            print("Each referral is assigned to only one hospital.\n")
        else:
            print(f"\n[WARNING] Found {len(duplicates)} referrals in multiple hospitals:\n")
            
            for dup in duplicates[:10]:  # Show first 10
                referral_id = dup[0]
                hospital_count = dup[1]
                hospital_ids = dup[2]
                
                # Get referral details
                cursor.execute("""
                    SELECT r.patient_name, r.created_at, u.role as creator_role
                    FROM referrals r
                    LEFT JOIN users u ON r.created_by = u.id
                    WHERE r.id = %s
                """, (referral_id,))
                ref_info = cursor.fetchone()
                
                if ref_info:
                    patient_name = ref_info[0]
                    created_at = ref_info[1]
                    creator_role = ref_info[2]
                    print(f"  Referral #{referral_id}: {patient_name}")
                    print(f"    - Created by: {creator_role}")
                    print(f"    - In {hospital_count} hospitals: {hospital_ids}")
                    print(f"    - Created: {created_at}")
                    print()
            
            if len(duplicates) > 10:
                print(f"  ... and {len(duplicates) - 10} more duplicates\n")
            
            print("\n" + "=" * 70)
            print("SOLUTION: Run cleanup_duplicates.py to fix this issue")
            print("=" * 70)
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"\n[ERROR] {e}")

if __name__ == "__main__":
    check_duplicates()
