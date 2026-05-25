#!/usr/bin/env python3
"""Fix RHU discharged patients template column references"""
import re

template_path = r'c:\Users\Mark Anthony Villaro\OneDrive\Documents\PHO Patient Refferal System Mark\templates\rhu_discharged_patients.html'

with open(template_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Fix column name mappings based on actual referrals table columns
replacements = [
    # r.patient_address -> r.present_address
    (r'data-address="{{ r\.patient_address if r\.patient_address else', 'data-address="{{ r.present_address if r.present_address else'),
    # r.contact -> r.patient_contact
    (r'data-contact="{{ r\.contact if r\.contact else', 'data-contact="{{ r.patient_contact if r.patient_contact else'),
    # r.suffix_name -> r.suffix
    (r'data-suffix-name="{{ r\.suffix_name if r\.suffix_name else', 'data-suffix-name="{{ r.suffix if r.suffix else'),
    # r.pwd, r.osca, etc. don't exist - replace with special_categories
    (r'data-pwd="{{ r\.pwd if r\.pwd else \'\'', 'data-pwd="{{ r.special_categories if "PWD" in (r.special_categories or "") else ""'),
    (r'data-osca="{{ r\.osca if r\.osca else \'\'', 'data-osca="{{ r.special_categories if "OSCA" in (r.special_categories or "") else ""'),
    (r'data-indigent="{{ r\.indigent if r\.indigent else \'\'', 'data-indigent="{{ r.special_categories if "INDIGENT" in (r.special_categories or "") else ""'),
    (r'data-solo="{{ r\.solo if r\.solo else \'\'', 'data-solo="{{ r.special_categories if "SOLO" in (r.special_categories or "") else ""'),
    (r'data-other-category="{{ r\.other_category if r\.other_category else \'\'', 'data-other-category=""'),
    # r.medicine, r.exercise, r.treatment, etc. don't exist in referrals - they're in discharge_method
    (r'data-medicine="{{ r\.medicine if r\.medicine else \'\'', 'data-medicine=""'),
    (r'data-exercise="{{ r\.exercise if r\.exercise else \'\'', 'data-exercise=""'),
    (r'data-treatment="{{ r\.treatment if r\.treatment else \'\'', 'data-treatment=""'),
    (r'data-health-teaching="{{ r\.health_teaching if r\.health_teaching else \'\'', 'data-health-teaching=""'),
    (r'data-opd="{{ r\.opd if r\.opd else \'\'', 'data-opd=""'),
    (r'data-diagnosis-method="{{ r\.diagnosis_method if r\.diagnosis_method else \'\'', 'data-diagnosis-method=""'),
]

for old, new in replacements:
    content = re.sub(old, new, content)

with open(template_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("✓ Fixed RHU discharged patients template column references")
