#!/usr/bin/env python3

# Read the file
with open('templates/hospital_incoming.html', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Fix the lines with escaped quotes
fixed_lines = []
for i, line in enumerate(lines, 1):
    # Fix data-insurance-status line
    if "data-insurance-status" in line and "\\'" in line:
        line = line.replace("\\'\\'", "''")
    # Fix data-allergy-other line  
    if "data-allergy-other" in line and "\\'" in line:
        line = line.replace("\\'\\'", "''")
    fixed_lines.append(line)

# Write back
with open('templates/hospital_incoming.html', 'w', encoding='utf-8') as f:
    f.writelines(fixed_lines)

print("Fixed escaped quotes in hospital_incoming.html")
print(f"Processed {len(fixed_lines)} lines")
