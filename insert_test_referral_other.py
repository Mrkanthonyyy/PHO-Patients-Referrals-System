import MySQLdb

conn = MySQLdb.connect(host='localhost', user='root', passwd='', db='referral_system')
cur = conn.cursor(MySQLdb.cursors.DictCursor)

# Get max ID to create a new test referral
cur.execute("SELECT MAX(id) as max_id FROM referrals")
result = cur.fetchone()
max_id = result['max_id'] + 1 if result['max_id'] else 1

# Insert test referral with custom "Other" values for past medical history, allergies, and complaint duration
cur.execute("""
    INSERT INTO referrals (
        patient_name, surname, first_name, middle_name, 
        chief_complaint, primary_diagnosis, 
        past_medical_history, past_medical_history_other,
        allergies, allergy_other,
        complaint_duration, complaint_duration_other,
        history_illness, family_history, medications,
        status, created_by, priority_level,
        gender, age, birthdate, civil_status, education, occupation,
        province, municipality, barangay, street_address, patient_contact,
        email, hospital_id
    ) VALUES (
        %s, %s, %s, %s, 
        %s, %s, 
        %s, %s,
        %s, %s,
        %s, %s,
        %s, %s, %s,
        %s, %s, %s,
        %s, %s, %s, %s, %s, %s,
        %s, %s, %s, %s, %s,
        %s, %s
    )
""", (
    'Test, Patient Three', 'Test', 'Patient', 'Three',
    'Chest Pain', 'Pneumonia',
    'Other', 'Chronic migraine with aura syndrome',
    'Other', 'Pollen and dust mites',
    'Other', 'Started 2 weeks after hiking trip',
    'Began with cough', 'Father has hypertension', 'Aspirin, Paracetamol',
    'pending', 1, 'serious',
    'Male', 45, '1979-01-15', 'Married', 'College', 'Engineer',
    'Laguna', 'Calamba', 'Aplaya', '123 Main Street', '09171234567',
    'hospital@test.com', 1
))

conn.commit()

# Verify the insertion
cur.execute("""
    SELECT id, patient_name, past_medical_history, past_medical_history_other,
           allergies, allergy_other, complaint_duration, complaint_duration_other
    FROM referrals
    WHERE id = %s
""", (max_id,))

result = cur.fetchone()
if result:
    print(f"Test referral ID {max_id} created successfully!")
    print(f"  Patient: {result['patient_name']}")
    print(f"  Past Medical History: {result['past_medical_history']}")
    print(f"  Past Medical History Other: {result['past_medical_history_other']}")
    print(f"  Allergies: {result['allergies']}")
    print(f"  Allergy Other: {result['allergy_other']}")
    print(f"  Complaint Duration: {result['complaint_duration']}")
    print(f"  Complaint Duration Other: {result['complaint_duration_other']}")
else:
    print("Error: Could not verify insertion")

conn.close()
