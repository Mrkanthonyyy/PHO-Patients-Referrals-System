import MySQLdb
import json

conn = MySQLdb.connect(host='localhost', user='root', passwd='', db='referral_system')
cur = conn.cursor(MySQLdb.cursors.DictCursor)

# Get max ID
cur.execute("SELECT MAX(id) as max_id FROM referrals")
result = cur.fetchone()
max_id = result['max_id'] + 1 if result['max_id'] else 1

attachments = ['test_report.pdf', 'lab_result.png']
attachments_json = '"[\"test_report.pdf\", \"lab_result.png\"]"'
# Note: we'll insert the JSON properly

cur.execute("""
    INSERT INTO referrals (
        patient_name, surname, first_name, middle_name,
        chief_complaint, primary_diagnosis,
        skin, extremities_other,
        status, created_by, priority_level,
        gender, age, birthdate,
        province, municipality, barangay, street_address, patient_contact,
        email, hospital_id, attachments
    ) VALUES (
        %s, %s, %s, %s,
        %s, %s,
        %s, %s,
        %s, %s, %s,
        %s, %s, %s,
        %s, %s, %s, %s, %s,
        %s, %s, %s
    )
""", (
    'Test Attachments', 'Test', 'Attach', 'Ment',
    'Check', 'N/A',
    None, '',
    'pending', 1, 'good',
    'Male', 40, '1985-01-01',
    'Laguna', 'Calamba', 'Poblacion', '123 Test St', '09181231234',
    'test@local', 1, json.dumps(attachments)
))

conn.commit()

cur.execute("SELECT id, patient_name, attachments FROM referrals WHERE id=%s", (max_id,))
row = cur.fetchone()
if row:
    print('Inserted ID', max_id)
    print('attachments:', row['attachments'])
else:
    print('Insert failed')
conn.close()