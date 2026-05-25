import re

# Read the file
with open('templates/hospital_incoming.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Define the attributes to insert after data-secondary-diagnosis-other
new_attributes = '''data-secondary-diagnosis-other="{{ r.secondary_diagnosis_other if r.secondary_diagnosis_other else '' }}"
                                        data-philhealth-id="{{ r.philhealth_id if r.philhealth_id else '' }}"
                                        data-philhealth-status="{{ r.philhealth_status if r.philhealth_status else '' }}"
                                        data-other-insurance="{{ r.other_insurance if r.other_insurance else '' }}"
                                        data-insurance-status="{{ r.insurance_status if r.insurance_status else '' }}"
                                        data-other-insurance-other="{{ r.other_insurance_other if r.other_insurance_other else '' }}"
                                        data-urgent-case="{{ r.urgent_case if r.urgent_case else '' }}"
                                        data-urgent-case-other="{{ r.urgent_case_other if r.urgent_case_other else '' }}"'''

# Find and replace all occurrences of data-secondary-diagnosis-other with new attributes
# This pattern matches the line with data-secondary-diagnosis-other and captures what comes after
pattern = r'data-secondary-diagnosis-other="{{ r\.secondary_diagnosis_other if r\.secondary_diagnosis_other else \'\' }}"([\s]*)(data-respiratory-rate)'

replacement = new_attributes + r'\1\2'

updated_content = re.sub(pattern, replacement, content)

# Count replacements
count = len(re.findall(pattern, content))

# Write back
with open('templates/hospital_incoming.html', 'w', encoding='utf-8') as f:
    f.write(updated_content)

print(f"Found and updated {count} occurrences of the pattern")
if count > 0:
    print("✓ Added missing data attributes (philhealth_id, philhealth_status, other_insurance, insurance_status, other_insurance_other, urgent_case, urgent_case_other) to hospital_incoming.html")
else:
    print("✗ No matches found. The pattern may have changed.")
