import json

# Test the JSON conversion logic
insurance_status_str = "Contributor, Active"
urgent_case_str = "OPD, ELECTIVE SURGERY"

# Convert like app.py does
if insurance_status_str:
    insurance_status = json.dumps([s.strip() for s in insurance_status_str.split(',')])
else:
    insurance_status = None

if urgent_case_str:
    urgent_case = json.dumps([s.strip() for s in urgent_case_str.split(',')])
else:
    urgent_case = None

print("Insurance Status (JSON):", insurance_status)
print("Urgent Case (JSON):", urgent_case)

# Test with empty strings
print("\nTesting with empty strings:")
insurance_status_empty = ""
urgent_case_empty = ""

if insurance_status_empty:
    result = json.dumps([s.strip() for s in insurance_status_empty.split(',')])
else:
    result = None

print("Empty insurance_status:", result)

# Verify they are valid JSON
import MySQLdb
conn = MySQLdb.connect(host='localhost', user='root', password='', database='referral_system')
cur = conn.cursor()

# Test JSON validation
cur.execute("SELECT JSON_VALID(%s)", (insurance_status,))
valid1 = cur.fetchone()[0]
print(f"\nInsurance Status JSON valid: {bool(valid1)}")

cur.execute("SELECT JSON_VALID(%s)", (urgent_case,))
valid2 = cur.fetchone()[0]
print(f"Urgent Case JSON valid: {bool(valid2)}")

conn.close()
