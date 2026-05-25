#!/usr/bin/env python3
"""Fix RHU discharged patients template to handle missing columns"""

import re

file_path = "templates/rhu_discharged_patients.html"

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the problematic lines with safe empty strings
content = re.sub(
    r'data-accepted-at="{{ r\.accepted_at\.strftime\(.*?\) if r\.accepted_at else \'\' }}"',
    'data-accepted-at=""',
    content
)

content = re.sub(
    r'data-admitted-at="{{ r\.admitted_at\.strftime\(.*?\) if r\.admitted_at else \'\' }}"',
    'data-admitted-at=""',
    content
)

# Replace the JavaScript variable assignments
content = re.sub(
    r'var accepted_at = button\.getAttribute\(\'data-accepted-at\'\);',
    "var accepted_at = '';  // Not available in RHU discharged view",
    content
)

content = re.sub(
    r'var admitted_at = button\.getAttribute\(\'data-admitted-at\'\);',
    "var admitted_at = '';  // Not available in RHU discharged view",
    content
)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("✓ Fixed RHU discharged patients template")
