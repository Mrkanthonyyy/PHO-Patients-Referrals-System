import re

# Read the file
with open('templates/hospital_incoming.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the incorrect data-philhealth-id with data-philhealth
# Replace the incorrect data-insurance-status with data-other-insurance-status
content = content.replace('data-philhealth-id="{{ r.philhealth_id if r.philhealth_id else \'\'', 'data-philhealth="{{ r.philhealth if r.philhealth else \'\'')
content = content.replace('data-insurance-status="{{ r.insurance_status if r.insurance_status else \'\'', 'data-other-insurance-status="{{ r.other_insurance_status if r.other_insurance_status else \'\'')

# Write back
with open('templates/hospital_incoming.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("✓ Fixed data attributes to use correct database column names")
print("  - data-philhealth-id → data-philhealth")
print("  - data-insurance-status → data-other-insurance-status")
