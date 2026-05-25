# Fix for Primary and Secondary Diagnosis "Other" Fields Display

## Summary of Problem
When users selected "Other" for Primary Diagnosis and Secondary Diagnosis in the hospital referral form and entered custom text, the view modal was:
1. Not capturing the custom text on the backend
2. Not storing it in the database
3. Not displaying it in the view modal

## Solution Implemented

### 1. **Backend Changes (app.py)** ✓
**Location**: hospital_referral_form() function around lines 670-795

#### Added handling for Primary Diagnosis "Other" (Line ~673-677):
```python
# Handle primary_diagnosis "Other" with specific text
primary_diagnosis_other = ""
if primary_diagnosis == "Other":
    primary_diagnosis_other = request.form.get("primary_diagnosis_other", "").strip()
    if primary_diagnosis_other:
        primary_diagnosis = primary_diagnosis_other
```

#### Added handling for Secondary Diagnosis "Other" (Line ~789-794):
```python
secondary_diagnosis = request.form.get("secondary_diagnosis", "")
# Handle secondary_diagnosis "Other" with specific text
secondary_diagnosis_other = ""
if secondary_diagnosis == "Other":
    secondary_diagnosis_other = request.form.get("secondary_diagnosis_other", "").strip()
    if secondary_diagnosis_other:
        secondary_diagnosis = secondary_diagnosis_other
```

#### Updated INSERT statement (Line ~815-821):
- Added `primary_diagnosis_other` and `secondary_diagnosis_other` columns to the INSERT statement
- Added corresponding values in the VALUES tuple

### 2. **HTML Data Attributes (hospital_incoming.html)** ✓
**Location**: View buttons in all 4 tabs (Incoming, Accepted, Admitted, All Referrals)

Added three new data attributes to each view button:
```html
data-primary-diagnosis="{{ r.primary_diagnosis if r.primary_diagnosis else '' }}"
data-primary-diagnosis-other="{{ r.primary_diagnosis_other if r.primary_diagnosis_other else '' }}"
data-secondary-diagnosis-other="{{ r.secondary_diagnosis_other if r.secondary_diagnosis_other else '' }}"
```

These attributes appear at lines:
- Tab 1 (Incoming): 1702-1706
- Tab 2 (Accepted): 1903-1907
- Tab 3 (Admitted): 2117-2121
- Tab 4 (All Referrals): 2348-2352

### 3. **JavaScript Display Logic (hospital_incoming.html)** ✓
**Location**: viewReferralModal event listener (lines ~3572-3585 and 3668-3696)

#### Added variable extraction (Line ~3572-3574):
```javascript
var primaryDiagnosis = button.getAttribute('data-primary-diagnosis') || '';
var primaryDiagnosisOther = button.getAttribute('data-primary-diagnosis-other') || '';
var secondaryDiagnosisOther = button.getAttribute('data-secondary-diagnosis-other') || '';
```

#### Added Primary Diagnosis display logic (Line ~3668-3676):
```javascript
// Primary Diagnosis: if "Other" selected, show custom diagnosis text
var primaryDiagDisplay = '';
if (primaryDiagnosis && primaryDiagnosis.trim().toUpperCase() === 'OTHER' && primaryDiagnosisOther) {
    primaryDiagDisplay = 'Other: ' + primaryDiagnosisOther;
} else {
    primaryDiagDisplay = primaryDiagnosis || diagnosisParts[1] || 'Not specified';
}
document.getElementById('viewPrimaryDiagnosis').textContent = primaryDiagDisplay;
```

#### Updated Secondary Diagnosis display logic (Line ~3682-3689):
```javascript
// Secondary Diagnosis: if "Other" selected, show the "other" value
var secondaryDiagDisplay = '';
if (secondaryDiagnosis && secondaryDiagnosis.trim().toUpperCase() === 'OTHER' && secondaryDiagnosisOther) {
    secondaryDiagDisplay = 'Other: ' + secondaryDiagnosisOther;
} else {
    secondaryDiagDisplay = secondaryDiagnosis || 'None';
}
document.getElementById('viewSecondaryDiagnosis').textContent = secondaryDiagDisplay;
```

## Test Data Created
Created test referral **ID 114** with:
- **Primary Diagnosis**: "Other: Atypical meningitis presentation"
- **Secondary Diagnosis**: "Other: Possible viral infection"
- **Complaint Duration**: "Other: Started 5 days after exposure to crowds"

## What Users Will Now See

When viewing the modal for a referral with "Other" selected:

### Before Fix:
- Primary Diagnosis: `Other` (just the word)
- Secondary Diagnosis: `Other` (just the word)
- Duration of Complaint: `Other (specify)` (just the dropdown value)

### After Fix:
- Primary Diagnosis: `Other: Atypical meningitis presentation` (label + custom value)
- Secondary Diagnosis: `Other: Possible viral infection` (label + custom value)
- Duration of Complaint: `Other: Started 5 days after exposure to crowds` (label + custom value)

## Testing Instructions

1. **Hard refresh browser**: Press `Ctrl+Shift+R` to clear cache
2. **Navigate to**: Hospital Dashboard → Incoming Referrals
3. **Look for**: Test patient "Test, Patient Diagnosis" (Referral ID 114)
4. **Click**: View button
5. **Verify**:
   - Primary Diagnosis shows "Other: Atypical meningitis presentation"
   - Secondary Diagnosis shows "Other: Possible viral infection"
   - Duration of Complaint shows "Other: Started 5 days after exposure to crowds"

## Related Fields Also Fixed Previously
These fields were already fixed in earlier commits:
- Past Medical History "Other" field
- Allergies "Other" and "Food" fields
- Complaint Duration "Other" field

## Database Columns Used
- `primary_diagnosis` - stores the selected value or custom text
- `primary_diagnosis_other` - stores the custom text from textbox
- `secondary_diagnosis` - stores the selected value or custom text
- `secondary_diagnosis_other` - stores the custom text from textbox

All columns already existed in the referrals table.
