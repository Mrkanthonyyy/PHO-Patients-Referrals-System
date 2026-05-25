import MySQLdb

conn = MySQLdb.connect(host='localhost', user='root', passwd='', db='referral_system')
cur = conn.cursor(MySQLdb.cursors.DictCursor)

# Get max ID to create a new test referral
cur.execute("SELECT MAX(id) as max_id FROM referrals")
result = cur.fetchone()
max_id = result['max_id'] + 1 if result['max_id'] else 1

# Insert test referral mimicking processed form where skin includes Others and extremities_other populated
skin_json = '["Warm & Dry","Pale","Mottled","Diaphoretic","Cyanotic","Extremeties (Upper/Lower: Cold)","Others"]'
extremities_other = 'aaa'

cur.execute("""
    INSERT INTO referrals (
        patient_name, surname, first_name, middle_name,
        chief_complaint, primary_diagnosis,
        skin, extremities_other,
        status, created_by, priority_level,
        gender, age, birthdate,
        province, municipality, barangay, street_address, patient_contact,
        email, hospital_id
    ) VALUES (
        %s, %s, %s, %s,
        %s, %s,
        %s, %s,
        %s, %s, %s,
        %s, %s, %s,
        %s, %s, %s, %s, %s,
        %s, %s
    )
""", (
    'Test Extremities Sim', 'Test', 'Extre', 'Mities',
    'Rash', 'Dermatitis',
    skin_json, extremities_other,
    'pending', 1, 'serious',
    'Female', 30, '1995-01-01',
    'Laguna', 'Calamba', 'Poblacion', '456 Test Ave', '09181234567',
    'test@local', 1
))

conn.commit()

# Verify the insertion
cur.execute("""
    SELECT id, patient_name, skin, extremities_other
    FROM referrals
    WHERE id = %s
""", (max_id,))

result = cur.fetchone()
if result:
    print(f"Test referral ID {max_id} created successfully!")
    print(f"  Patient: {result['patient_name']}")
    print(f"  Skin (raw): {result['skin']}")
    print(f"  Extremities Other: {result['extremities_other']}")
else:
    print("Error: Could not verify insertion")

conn.close()