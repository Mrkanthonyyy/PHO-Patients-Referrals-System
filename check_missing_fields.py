#!/usr/bin/env python3
"""
Compare which data attributes are expected in hospital_incoming.html 
but NOT being populated from the RHU form submission
"""

# Expected data attributes from hospital_incoming.html (from lines 1656-1740)
expected_attributes = [
    'referral_id',
    'patient_name',
    'patient_id',
    'age',
    'gender',
    'address',
    'contact',
    'diagnosis',
    'priority_level',
    'referring_facility',
    'patient_location',
    'created_at',
    'status',
    'medical_history',
    'allergies',
    'medications',
    'vital_signs',
    'bmi',
    'philhealth',
    'urgent_case',
    'loc',
    'skin_condition',
    'recommendations',
    'setup_required',
    'additional_notes',
    'surname',
    'first_name',
    'middle_name',
    'suffix_name',
    'suffix_other',
    'birthdate',
    'civil_status',
    'civil_status_other',
    'education',
    'education_other',
    'occupation',
    'occupation_other',
    'province',
    'municipality',
    'barangay',
    'street_address',
    'patient_contact',
    'special_categories',
    'source_info_name',
    'relationship',
    'complaint_duration',
    'complaint_duration_other',
    'primary_diagnosis',
    'primary_diagnosis_other',
    'secondary_diagnosis',
    'secondary_diagnosis_other',
    'philhealth_status',
    'philhealth_other',
    'other_insurance',
    'other_insurance_status',
    'other_insurance_other',
    'urgent_case_other',
    'respiratory_rate',
    'oxygen_saturation',
    'height',
    'weight',
    'allergy_other',
    'family_history',
    'past_medical_history',
    'past_medical_history_other',
    'ward_specify',
    'attachments',
    'clinical_findings',
    'extremities',
    'extremities_other',
    'icd_code',
    'loc_other',
    'recommendation_other',
    'setup_required_other',
    'referred_by',
    'icd_code_display',
    'accepted_at',
    'admitted_at',
    'returned_at',
    'discharged_at',
    'bed_type',
]

# Fields that are captured in app.py POST handler (based on data{} dictionary)
captured_fields = [
    'email',
    'navigator_name',
    'patient_name',
    'birthdate',
    'civil_status',
    'education',
    'occupation',
    'present_address',
    'patient_contact',
    'special_categories',
    'source_info_name',
    'relationship',
    'chief_complaint',
    'complaint_duration',
    'history_illness',
    'past_medical_history',
    'family_history',
    'medications',
    'allergies',
    'primary_diagnosis',
    'secondary_diagnosis',
    'icd_code',
    'clinical_findings',
    'philhealth',
    'contribution_status',
    'other_insurance',
    'insurance_status',
    'blood_pressure',
    'heart_rate',
    'respiratory_rate',
    'temperature',
    'oxygen_saturation',
    'height',
    'weight',
    'bmi',
    'urgent_case',
    'loc',
    'skin',
    'extremities',
    'recommendation',
    'setup_required',
    'ward_specify',
    'additional_notes',
    'created_by',
    'rhu_id',
    'attachments',
    'suffix',
    'suffix_other',
    'civil_status_other',
    'education_other',
    'complaint_duration_other',
    'primary_diagnosis_other',
    'secondary_diagnosis_other',
]

print("=" * 80)
print("EXPECTED ATTRIBUTES IN HOSPITAL VIEW")
print("=" * 80)
print(f"Total expected: {len(expected_attributes)}")
print()

print("=" * 80)
print("MISSING FIELDS (Expected but not captured in app.py)")
print("=" * 80)
missing = []
for attr in expected_attributes:
    if attr not in captured_fields:
        # Try to find equivalent mapping
        if attr == 'patient_id':
            print(f"  ✓ {attr} - generated from referral_id in template")
        elif attr == 'age':
            print(f"  ? {attr} - should be calculated from birthdate, not captured directly")
        elif attr == 'address':
            print(f"  ~ {attr} - similar to 'present_address' or 'street_address'")
        elif attr == 'contact':
            print(f"  ✓ {attr} - captured as 'patient_contact'")
        elif attr == 'diagnosis':
            print(f"  ~ {attr} - captured as 'chief_complaint' and 'primary_diagnosis'")
        elif attr == 'priority_level':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'status':
            print(f"  ~ {attr} - set to 'pending' in template")
        elif attr == 'medical_history':
            print(f"  ✓ {attr} - captured as 'history_illness'")
        elif attr == 'skin_condition':
            print(f"  ✓ {attr} - captured as 'skin'")
        elif attr == 'recommendations':
            print(f"  ✓ {attr} - captured as 'recommendation'")
        elif attr == 'province':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'municipality':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'barangay':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'street_address':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'gender':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'occupation_other':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'surname':
            print(f"  ❌ MISSING: {attr} - broken into parts, not captured separately!")
            missing.append(attr)
        elif attr == 'first_name':
            print(f"  ❌ MISSING: {attr} - broken into parts, not captured separately!")
            missing.append(attr)
        elif attr == 'middle_name':
            print(f"  ❌ MISSING: {attr} - broken into parts, not captured separately!")
            missing.append(attr)
        elif attr == 'philhealth_status':
            print(f"  ✓ {attr} - captured as 'contribution_status'")
        elif attr == 'other_insurance_status':
            print(f"  ✓ {attr} - captured as 'insurance_status'")
        elif attr == 'allergy_other':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'extremities_other':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'loc_other':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'recommendation_other':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'setup_required_other':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'referred_by':
            print(f"  ❌ MISSING: {attr} - not being captured!")
            missing.append(attr)
        elif attr == 'accepted_at':
            print(f"  ~ {attr} - set by system after acceptance")
        elif attr == 'admitted_at':
            print(f"  ~ {attr} - set by system after admission")
        elif attr == 'returned_at':
            print(f"  ~ {attr} - set by system if returned")
        elif attr == 'discharged_at':
            print(f"  ~ {attr} - set by system if discharged")
        elif attr == 'bed_type':
            print(f"  ~ {attr} - set by hospital after admission")
        else:
            print(f"  ❌ MISSING: {attr}")
            missing.append(attr)

print()
print("=" * 80)
print(f"CRITICAL MISSING FIELDS: {len([m for m in missing if m not in ['accepted_at', 'admitted_at', 'returned_at', 'discharged_at', 'bed_type']])}")
print("=" * 80)
for m in missing:
    if m not in ['accepted_at', 'admitted_at', 'returned_at', 'discharged_at', 'bed_type']:
        print(f"  - {m}")
