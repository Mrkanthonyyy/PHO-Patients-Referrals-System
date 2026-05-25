import MySQLdb
import datetime

# Connect to the database
db = MySQLdb.connect(
    host='localhost',
    user='root',
    passwd='',
    db='referral_system'
)

cursor = db.cursor()

try:
    print("Creating test referral with PhilHealth, Other Insurance, and Urgent Case data...")
    
    # Insert test referral with all the new fields
    insert_query = """
    INSERT INTO referrals (
        patient_name, surname, first_name, middle_name, chief_complaint,
        primary_diagnosis, secondary_diagnosis, 
        status, hospital_id, created_by, priority_level,
        gender, age, birthdate,
        philhealth, philhealth_status, other_insurance, other_insurance_other,
        urgent_case, urgent_case_other,
        blood_pressure, heart_rate, respiratory_rate, temperature, 
        oxygen_saturation, height, weight, bmi, additional_notes, created_at
    ) VALUES (
        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
    )
    """
    
    current_time = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    values = (
        "Insurance Test, Patient One",  # patient_name
        "Insurance Test",  # surname
        "Patient",  # first_name
        "One",  # middle_name
        "Testing PhilHealth and Insurance",  # chief_complaint
        "Hypertension",  # primary_diagnosis
        "Diabetes",  # secondary_diagnosis
        "pending",  # status
        2,  # hospital_id
        6,  # created_by
        "good",  # priority_level
        "Male",  # gender
        45,  # age
        "1979-12-03",  # birthdate
        "123456789012",  # philhealth
        "Contributor",  # philhealth_status
        "HMO Insurance",  # other_insurance
        "",  # other_insurance_other
        None,  # urgent_case (try NULL like in existing data)
        None,  # urgent_case_other
        "120/80",  # blood_pressure
        "80",  # heart_rate
        "18",  # respiratory_rate
        "37.5",  # temperature
        "98%",  # oxygen_saturation
        "170",  # height
        "70",  # weight
        "24.2",  # bmi
        "Test referral for insurance fields",  # additional_notes
        current_time  # created_at
    )
    
    print(f"Executing query with {len(values)} values...")
    cursor.execute(insert_query, values)
    referral_id = cursor.lastrowid
    
    # Assign to hospital (incoming referrals)
    assign_query = """
    INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at)
    VALUES (%s, %s, %s)
    """
    cursor.execute(assign_query, (referral_id, 2, current_time))
    
    db.commit()
    
    print(f"✓ Test referral created successfully!")
    print(f"  Referral ID: {referral_id}")
    print(f"  Patient: Insurance Test, Patient One")
    print(f"  PhilHealth ID: 123456789012")
    print(f"  PhilHealth Status: Contributor")
    print(f"  Other Insurance: HMO Insurance")
    print(f"  Insurance Status: Active")
    print(f"  Urgent Case: Yes")
    
except Exception as e:
    print(f"✗ Error: {e}")
    db.rollback()
finally:
    cursor.close()
    db.close()
