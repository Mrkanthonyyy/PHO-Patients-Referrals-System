#!/usr/bin/env python3
"""
Script to insert a test referral with Primary Diagnosis, Secondary Diagnosis, 
Complaint Duration, and other "Other" fields all set to test the display
"""

import MySQLdb

# Connect to database
conn = MySQLdb.connect(host='localhost', user='root', passwd='', db='referral_system')
cursor = conn.cursor()

# Get max referral ID
cursor.execute("SELECT MAX(id) FROM referrals")
result = cursor.fetchone()
max_id = result[0] if result[0] else 0
test_referral_id = max_id + 1

print(f"\nCreating test referral #{test_referral_id}...")

# Insert test referral with all "Other" fields filled
insert_query = """
INSERT INTO referrals (
    patient_name, surname, first_name, middle_name, 
    chief_complaint, primary_diagnosis, primary_diagnosis_other,
    secondary_diagnosis, secondary_diagnosis_other,
    complaint_duration, complaint_duration_other,
    past_medical_history, past_medical_history_other,
    allergies, allergy_other,
    status, hospital_id, created_by, priority_level
) VALUES (
    %s, %s, %s, %s,
    %s, %s, %s,
    %s, %s,
    %s, %s,
    %s, %s,
    %s, %s,
    %s, %s, %s, %s
)
"""

values = (
    'Test, Patient Diagnosis',  # patient_name
    'Test',  # surname
    'Patient',  # first_name
    'Diagnosis',  # middle_name
    'Severe headache and fever',  # chief_complaint
    'Other',  # primary_diagnosis
    'Atypical meningitis presentation',  # primary_diagnosis_other
    'Other',  # secondary_diagnosis
    'Possible viral infection',  # secondary_diagnosis_other
    'Other (specify)',  # complaint_duration
    'Started 5 days after exposure to crowds',  # complaint_duration_other
    'Other',  # past_medical_history
    'Chronic migraines',  # past_medical_history_other
    'Other',  # allergies
    'Sulfonamide antibiotics',  # allergy_other
    'pending',  # status
    1,  # hospital_id
    1,  # created_by
    'critical'  # priority_level
)

cursor.execute(insert_query, values)
conn.commit()

# Retrieve and display the inserted data
cursor.execute("""
    SELECT id, patient_name, primary_diagnosis, primary_diagnosis_other,
           secondary_diagnosis, secondary_diagnosis_other,
           complaint_duration, complaint_duration_other,
           past_medical_history, past_medical_history_other,
           allergies, allergy_other
    FROM referrals WHERE id = %s
""", (test_referral_id,))

result = cursor.fetchone()
if result:
    print(f"\n✓ Test referral created successfully!")
    print(f"  Referral ID: {result[0]}")
    print(f"  Patient: {result[1]}")
    print(f"  Primary Diagnosis: {result[2]}")
    print(f"  Primary Diagnosis Other: {result[3]}")
    print(f"  Secondary Diagnosis: {result[4]}")
    print(f"  Secondary Diagnosis Other: {result[5]}")
    print(f"  Complaint Duration: {result[6]}")
    print(f"  Complaint Duration Other: {result[7]}")
    print(f"  Past Medical History: {result[8]}")
    print(f"  Past Medical History Other: {result[9]}")
    print(f"  Allergies: {result[10]}")
    print(f"  Allergy Other: {result[11]}")
else:
    print("Error retrieving inserted data")

cursor.close()
conn.close()

print("\nTest data ready! View modal should display:")
print("  Primary Diagnosis: 'Other: Atypical meningitis presentation'")
print("  Secondary Diagnosis: 'Other: Possible viral infection'")
print("  Complaint Duration: 'Other: Started 5 days after exposure to crowds'")
