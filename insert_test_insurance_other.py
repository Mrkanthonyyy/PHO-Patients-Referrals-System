import MySQLdb

conn = MySQLdb.connect(host='localhost', user='root', passwd='', db='referral_system')
cur = conn.cursor(MySQLdb.cursors.DictCursor)

# Get max ID
cur.execute("SELECT MAX(id) as max_id FROM referrals")
result = cur.fetchone()
max_id = result['max_id'] + 1 if result['max_id'] else 1

cur.execute("""
INSERT INTO referrals (
    patient_name, surname, first_name, middle_name,
    chief_complaint, primary_diagnosis,
    other_insurance, insurance_status, other_insurance_other,
    status, created_by, priority_level,
    gender, age, birthdate,
    province, municipality, barangay, street_address, patient_contact,
    email, hospital_id
) VALUES (
    %s, %s, %s, %s,
    %s, %s,
    %s, %s, %s,
    %s, %s, %s,
    %s, %s, %s,
    %s, %s, %s, %s, %s,
    %s, %s
)
""", (
    'Test Insurance', 'Test', 'Ins', 'Urance',
    'Test complaint', 'Test diagnosis',
    'BlueCross', '["Contributor","Other"]', 'Covers emergency only',
    'pending', 1, 'serious',
    'Female', 40, '1986-05-05',
    'Laguna', 'Calamba', 'Poblacion', '789 Test Blvd', '09181239876',
    'test@local', 1
))

conn.commit()
cur.execute("SELECT id, other_insurance, insurance_status, other_insurance_other FROM referrals WHERE id = %s", (max_id,))
res = cur.fetchone()
if res:
    print('Inserted ID', res['id'])
    print('other_insurance:', res['other_insurance'])
    print('insurance_status:', res['insurance_status'])
    print('other_insurance_other:', res['other_insurance_other'])
else:
    print('Insert failed')

conn.close()