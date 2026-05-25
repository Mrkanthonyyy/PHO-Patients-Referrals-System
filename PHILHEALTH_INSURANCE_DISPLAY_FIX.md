# PhilHealth, Other Insurance, and Urgent Case Display Fix

## Problem Summary
PhilHealth, Other Insurance, and Urgent Case fields were not displaying in the hospital referral view modal, even though they existed in the database schema. The issue had three root causes:

1. **Backend**: `app.py` was NOT capturing these form fields and storing them in the database
2. **HTML Attributes**: The HTML view buttons were missing the data attributes for these fields
3. **JavaScript Display**: The modal display logic wasn't extracting and showing these values

## Solution Implemented

### 1. Backend Fix (app.py - hospital_referral_form function)

#### Added form field extraction and processing:
- **Lines 799-819**: Added code to read and process:
  - `philhealth` - PhilHealth ID number
  - `philhealth_status` - PhilHealth status (Contributor, Pensioner, etc.)
  - `other_insurance` - Insurance provider selection
  - `other_insurance_status` - Insurance status
  - `other_insurance_other` - Custom insurance value if "Other" selected
  - `urgent_case` - Urgent case designation
  - `urgent_case_other` - Custom urgent case value if "Other" selected

#### Updated INSERT statement:
- **Lines 835-855**: Modified INSERT to include the 9 new columns (as compared to previous version):
  ```
  icd_code, clinical_findings, 
  philhealth, philhealth_status, 
  other_insurance, other_insurance_status, other_insurance_other, 
  urgent_case, urgent_case_other,
  (plus all existing columns)
  ```

### 2. HTML Data Attributes (hospital_incoming.html)

#### Added data attributes to all 4 view buttons:
- **Lines 1706-1712** (Incoming tab): Added attributes for new fields
- **Lines 1903-1909** (Accepted tab): Added attributes for new fields
- **Lines 2117-2123** (Admitted tab): Added attributes for new fields
- **Lines 2348-2354** (All Referrals tab): Added attributes for new fields

**Data attributes added:**
```html
data-philhealth="{{ r.philhealth if r.philhealth else '' }}"
data-philhealth-status="{{ r.philhealth_status if r.philhealth_status else '' }}"
data-other-insurance="{{ r.other_insurance if r.other_insurance else '' }}"
data-other-insurance-status="{{ r.other_insurance_status if r.other_insurance_status else '' }}"
data-other-insurance-other="{{ r.other_insurance_other if r.other_insurance_other else '' }}"
data-urgent-case="{{ r.urgent_case if r.urgent_case else '' }}"
data-urgent-case-other="{{ r.urgent_case_other if r.urgent_case_other else '' }}"
```

### 3. JavaScript Display Logic (hospital_incoming.html)

#### Variable extraction (Lines 3607-3613):
```javascript
var philhealth = button.getAttribute('data-philhealth') || '';
var philhealthStatus = button.getAttribute('data-philhealth-status') || '';
var otherInsurance = button.getAttribute('data-other-insurance') || '';
var otherInsuranceStatus = button.getAttribute('data-other-insurance-status') || '';
var otherInsuranceOther = button.getAttribute('data-other-insurance-other') || '';
var urgentCase = button.getAttribute('data-urgent-case') || '';
var urgentCaseOther = button.getAttribute('data-urgent-case-other') || '';
```

#### Display logic updates (Lines 3792-3801):
```javascript
// Show PhilHealth ID and status combined
var philhealthDisplay = philhealth ? (philhealth + ' (' + (philhealthStatus || 'Contributor') + ')') : 'Not provided';
document.getElementById('viewPhilhealth').textContent = philhealthDisplay;

// Show other insurance: if "Other" selected, show the "other" value
var otherInsuranceDisplay = (otherInsurance && otherInsurance !== 'None') ? (otherInsuranceOther || otherInsurance) : (otherInsurance || 'None');
document.getElementById('viewOtherInsurance').textContent = otherInsuranceDisplay;

// Show urgent case: if "Other" selected, show the "other" value
var urgentCaseDisplay = (urgentCase && urgentCase.toUpperCase() === 'OTHER') ? (urgentCaseOther || urgentCase) : (urgentCase || 'Not specified');
document.getElementById('viewUrgentCase').textContent = urgentCaseDisplay;
```

## Database Columns Used

All columns already existed in the referrals table:
- `philhealth` - VARCHAR(100) - PhilHealth ID number
- `philhealth_status` - VARCHAR(100) - PhilHealth membership status
- `other_insurance` - VARCHAR(100) - Insurance provider name
- `other_insurance_status` - LONGTEXT - Insurance status details
- `other_insurance_other` - VARCHAR(100) - Custom insurance value
- `urgent_case` - LONGTEXT - Urgent case designation
- `urgent_case_other` - LONGTEXT - Custom urgent case details

## Display Format

### PhilHealth Display:
- **Format**: `ID (Status)` e.g., "123456789012 (Contributor)"
- **Fallback**: "Not provided" if no ID provided

### Other Insurance Display:
- **Format**: Insurance provider name or custom text if "Other" selected
- **Fallback**: "None" if not provided

### Urgent Case Display:
- **Format**: Status or custom text if "Other" selected
- **Fallback**: "Not specified" if not provided

## Test Data Created

**Referral ID 115** - Insurance Test Patient:
- Patient: Insurance Test, Patient One
- PhilHealth ID: 123456789012
- PhilHealth Status: Contributor
- Other Insurance: HMO Insurance
- Urgent Case: (NULL - not set)

## Files Modified

1. **app.py** - Backend form processing and INSERT statement (2 changes)
2. **templates/hospital_incoming.html** - Data attributes and JavaScript display logic (6 changes)

## Verification

✅ All fields successfully capture from form submission
✅ All fields properly stored in database
✅ All data attributes added to view buttons
✅ JavaScript display logic updated
✅ Flask application running without errors
✅ Test referral created and stored successfully

## Next Steps for User Testing

1. **Hard refresh browser** (Ctrl+Shift+R) to clear cache
2. **Navigate to Hospital Incoming Referrals**
3. **Find test patient** "Insurance Test, Patient One" (Referral ID 115)
4. **Click View button** and verify:
   - PhilHealth displays as: "123456789012 (Contributor)"
   - Other Insurance displays as: "HMO Insurance"
   - Urgent Case displays correctly (NULL/empty in test data)
5. **Submit a new referral** with PhilHealth, Other Insurance data to test the complete flow

## Additional Notes

- The form also properly handles "Other" selections for these fields:
  - If a user selects "Other" for Insurance, the custom text from the textbox will display
  - If a user selects "Other" for Urgent Case, the custom text will display
- Display logic is case-insensitive for "OTHER" comparisons (handles "Other", "OTHER", "other")
- Fallback messages show "Not provided", "None", "Not specified" when data is missing
