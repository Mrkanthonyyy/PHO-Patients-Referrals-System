#!/usr/bin/env python3
"""
Script to add primary_diagnosis and secondary_diagnosis_other data attributes
to hospital_incoming.html button elements
"""

import re

# Read the file
with open('templates/hospital_incoming.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Pattern to find the complaint_duration_other line and add primary diagnosis attributes after it
# This pattern looks for the specific sequence and adds the new attributes

# Pattern: find data-complaint-duration-other="{{ r.complaint_duration_other...
# and data-secondary-diagnosis="{{ r.secondary-diagnosis...
# We'll insert the new attributes between them

pattern = r'(data-complaint-duration-other="[^"]*")\s+(data-secondary-diagnosis="[^"]*")'
replacement = r'\1\n                                            data-primary-diagnosis="{{ r.primary_diagnosis if r.primary_diagnosis else \'\' }}"\n                                            data-primary-diagnosis-other="{{ r.primary_diagnosis_other if r.primary_diagnosis_other else \'\' }}"\n                                            \2\n                                            data-secondary-diagnosis-other="{{ r.secondary_diagnosis_other if r.secondary_diagnosis_other else \'\' }}"'

# Count replacements
matches = len(re.findall(pattern, content))
print(f"Found {matches} occurrences to update")

# Replace all occurrences
content = re.sub(pattern, replacement, content)

# Write back
with open('templates/hospital_incoming.html', 'w', encoding='utf-8') as f:
    f.write(content)

print(f"Updated hospital_incoming.html - added data attributes")
