# Quick Database Migration Guide

## What Was Done
✓ All frontend changes completed
✓ All JavaScript logic in place
✓ Database migration files created
⏳ Database columns still need to be created

---

## STEP 1: Choose Your Migration Method

### Method A: Using Python (Recommended - Handles Errors)
```bash
cd "c:\Users\Mark Anthony Villaro\OneDrive\Documents\PHO Patient Refferal System Mark"
python add_missing_referral_columns.py
```

**Output example:**
```
✓ Added column: suffix_other
✓ Added column: education_other
...
✓ Migration completed successfully!
```

### Method B: Using Raw SQL (Direct Approach)
Copy-paste the SQL into MySQL Workbench or command line:

```sql
-- Copy from add_missing_referral_columns.sql and run all statements
ALTER TABLE referrals ADD COLUMN suffix_other VARCHAR(100) NULL;
ALTER TABLE referrals ADD COLUMN education_other VARCHAR(100) NULL;
-- ... etc
```

---

## STEP 2: Verify Migration Success

Check if columns were created:
```sql
DESCRIBE referrals;
-- Look for these new columns in the list:
-- - suffix_other
-- - education_other
-- - occupation_other
-- - extremities_other
-- - loc_other
-- - recommendation_other
-- - setup_required_other
-- - urgent_case_other
-- - other_insurance_other
-- - philhealth_id
-- - philhealth_status
-- - referred_by
-- - icd_code
```

Or count total columns:
```sql
SELECT COUNT(*) as total_columns FROM INFORMATION_SCHEMA.COLUMNS 
WHERE TABLE_NAME = 'referrals' AND TABLE_SCHEMA = 'referral_system';
```

Expected columns before: ~50
Expected columns after: ~63

---

## STEP 3: Test the View Modal

1. **Login** as hospital user
2. **Navigate** to Hospital Incoming Referrals
3. **Click** "View" button on any referral
4. **Check** that patient info displays correctly

**Test with "Other" values:**
- Create a test referral with "Other" options selected
- Verify custom values display in the modal
- Check PhilHealth format: "ID (Status)"

---

## Files in Your Workspace

### New Files Created:
```
add_missing_referral_columns.py         ← Run this for Python migration
add_missing_referral_columns.sql         ← Use this for direct SQL
IMPLEMENTATION_SUMMARY.md               ← Complete guide
IMPLEMENTATION_CHECKLIST.md             ← Task checklist
QUICK_MIGRATION_GUIDE.md                ← This file
```

### Modified Files:
```
templates/hospital_incoming.html        ← Updated with data attributes
```

---

## Database Connection Details (For Reference)

In your app.py, you likely use:
```python
conn = MySQLdb.connect(
    host='localhost',
    user='root',
    password='your_password',  # Set your password here
    database='referral_system'
)
```

The migration script assumes this default connection. If different, edit the Python script.

---

## Common Issues & Solutions

### Issue: "Connection refused" error
**Solution:** 
- Check if MySQL server is running
- Verify connection details in the script

### Issue: "Duplicate column" error
**Solution:** 
- Columns already exist (OK - safe to ignore)
- Check with: `DESCRIBE referrals;`

### Issue: "Access denied" error
**Solution:**
- Use MySQL Workbench instead of command line
- Or provide correct MySQL user credentials

### Issue: View modal still shows old data
**Solution:**
- Clear browser cache (Ctrl+Shift+R)
- Check that new data attributes are in the button

---

## One-Line Quick Commands

### Check if migration worked:
```sql
SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_NAME='referrals' AND TABLE_SCHEMA='referral_system';
```

### List all new columns:
```sql
SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS 
WHERE TABLE_NAME='referrals' 
AND COLUMN_NAME IN ('suffix_other','education_other','occupation_other','extremities_other','loc_other','recommendation_other','setup_required_other','urgent_case_other','other_insurance_other','philhealth_id','philhealth_status','referred_by','icd_code');
```

### Check a specific column:
```sql
DESCRIBE referrals suffix_other;
```

---

## Expected Result After Migration

The view modal will now properly display:

✓ **Suffix field** - Shows custom value if "Other" selected  
✓ **Education** - Shows custom value if "Other" selected  
✓ **Occupation** - Shows custom value if "Other" selected  
✓ **Secondary Diagnosis** - Falls back to clinical_findings for "Other"  
✓ **PhilHealth ID + Status** - Combined format "ID (Status)"  
✓ **Other Insurance** - Shows custom value if "Other" selected  
✓ **Urgent Case** - Shows custom value if "OTHER" selected  
✓ **Level of Consciousness** - Shows custom value if "OTHER" selected  
✓ **Skin/Extremities** - Shows custom value if "OTHER" selected  
✓ **Recommendations** - Shows custom value if "OTHER" selected  
✓ **Setup Required** - Shows custom value if "OTHER" selected  
✓ **Referred By** - Shows actual person name  
✓ **Attachments** - Display in modal  

---

## Timeline

- **Now**: Run database migration
- **5 minutes**: Verify columns created
- **10 minutes**: Test view modal
- **15 minutes**: Test with "Other" values
- **Done**: System ready for production

---

## Support Contact

If issues occur:
1. Check error message
2. Refer to "Common Issues" section above
3. Review IMPLEMENTATION_SUMMARY.md for detailed guide
4. Check hospital_incoming.html JavaScript (lines 3476+)

---

**Status**: ✓ Ready to proceed with migration
**Estimated Time**: 15-20 minutes total
**Risk Level**: Low (columns are nullable, non-breaking)

Good luck! 🚀
