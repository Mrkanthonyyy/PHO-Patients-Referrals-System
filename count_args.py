import re

# Read the app.py file
with open('app.py', 'r') as f:
    content = f.read()

# Find the INSERT statement
insert_match = re.search(r'INSERT INTO referrals \((.*?)\)\s+VALUES \((.*?)\)\s+""",', content, re.DOTALL)

if insert_match:
    columns_str = insert_match.group(1)
    values_str = insert_match.group(2)
    
    # Count columns
    columns = [col.strip() for col in re.split(r',', columns_str) if col.strip()]
    num_columns = len(columns)
    
    # Count %s placeholders
    num_placeholders = values_str.count('%s')
    
    print(f"Number of columns: {num_columns}")
    print(f"Number of placeholders: {num_placeholders}")
    print()
    
    if num_columns != num_placeholders:
        print(f"MISMATCH: {num_columns} columns but {num_placeholders} placeholders!")
        print()
        print("Columns:")
        for i, col in enumerate(columns, 1):
            print(f"  {i}. {col}")
    else:
        print("✓ Column count matches placeholder count")
        
    # Now count the actual values in the tuple
    values_match = re.search(r'\)\), \((.*?)\)\)', content, re.DOTALL)
    if values_match:
        values_str = values_match.group(1)
        # This is a rough count - split by commas but account for function calls
        # Just count the lines
        value_lines = values_str.strip().split('\n')
        print(f"\nApproximate value lines: {len(value_lines)}")
else:
    print("Could not find INSERT statement")
