#!/usr/bin/env python3
"""
Fix escaped quotes in hospital_incoming.html - handle all variants
"""

with open('templates/hospital_incoming.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix all backslash-escaped single quotes
# Pattern: \'\' should become ''
content = content.replace("\\''", "''")
content = content.replace("\\'", "'")

with open('templates/hospital_incoming.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed all escaped quotes in hospital_incoming.html")
