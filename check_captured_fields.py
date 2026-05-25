#!/usr/bin/env python3
"""
Query the latest RHU referral to see what fields are now being captured
"""
import mysql.connector

conn = mysql.connector.connect(host='localhost', user='root', password='', database='referral_system')
cursor = conn.cursor(dictionary=True)

# Get latest RHU referral (created_by being a user ID means it's from an RHU)
cursor.execute('''
    SELECT 
        id, surname, first_name, middle_name,
        gender, age, province, municipality, barangay, street_address,
        civil_status, civil_status_other,
        education, education_other,
        occupation, occupation_other,
        primary_diagnosis, primary_diagnosis_other,
        secondary_diagnosis, secondary_diagnosis_other,
        urgent_case, urgent_case_other,
        loc, loc_other,
        extremities, extremities_other,
        recommendation, recommendation_other,
        setup_required, setup_required_other,
        allergies, allergy_other,
        philhealth, philhealth_status, philhealth_other,
        other_insurance, insurance_status, other_insurance_other,
        past_medical_history, past_medical_history_other,
        created_at
    FROM referrals 
    WHERE rhu_id IS NOT NULL OR created_by IN (SELECT id FROM users WHERE role='rhu')
    ORDER BY id DESC 
    LIMIT 1
''')

result = cursor.fetchone()

if result:
    print("=" * 80)
    print(f"REFERRAL ID: {result['id']}")
    print(f"Created: {result['created_at']}")
    print("=" * 80)
    print()
    
    # Check each category
    print("PATIENT INFO:")
    print(f"  Name: {result['surname']}, {result['first_name']} {result['middle_name']}")
    print(f"  Gender: {result['gender']}")
    print(f"  Age: {result['age']}")
    print(f"  Address: {result['street_address']}, {result['barangay']}, {result['municipality']}, {result['province']}")
    print()
    
    print("DEMOGRAPHICS:")
    print(f"  Civil Status: {result['civil_status']} (other: {result['civil_status_other']})")
    print(f"  Education: {result['education']} (other: {result['education_other']})")
    print(f"  Occupation: {result['occupation']} (other: {result['occupation_other']})")
    print()
    
    print("DIAGNOSIS:")
    print(f"  Primary: {result['primary_diagnosis']} (other: {result['primary_diagnosis_other']})")
    print(f"  Secondary: {result['secondary_diagnosis']} (other: {result['secondary_diagnosis_other']})")
    print()
    
    print("ASSESSMENT:")
    print(f"  Urgent Case: {result['urgent_case']} (other: {result['urgent_case_other']})")
    print(f"  LOC: {result['loc']} (other: {result['loc_other']})")
    print(f"  Extremities: {result['extremities']} (other: {result['extremities_other']})")
    print(f"  Recommendation: {result['recommendation']} (other: {result['recommendation_other']})")
    print(f"  Setup Required: {result['setup_required']} (other: {result['setup_required_other']})")
    print()
    
    print("ALLERGIES & INSURANCE:")
    print(f"  Allergies: {result['allergies']} (other: {result['allergy_other']})")
    print(f"  PhilHealth: {result['philhealth']} (status: {result['philhealth_status']}, other: {result['philhealth_other']})")
    print(f"  Other Insurance: {result['other_insurance']} (status: {result['insurance_status']}, other: {result['other_insurance_other']})")
    print()
    
    print("MEDICAL HISTORY:")
    print(f"  Past Medical History: {result['past_medical_history']} (other: {result['past_medical_history_other']})")
    
else:
    print("No RHU referrals found!")

cursor.close()
conn.close()
