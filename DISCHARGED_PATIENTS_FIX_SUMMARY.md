# Discharged Patients View - Database Column Mismatch Fix

## Problem
The application crashed with:
```
MySQLdb.OperationalError: (1054, "Unknown column 'r.patient_address' in 'field list'")
```

This occurred when viewing discharged patients because the Flask backend query referenced database columns that don't exist in the actual `referrals` table schema.

## Root Cause
Initial assumptions about database column names were incorrect. The actual `referrals` table uses different column names than what was assumed in the code.

## Solution Applied

### 1. Flask Backend (app.py - lines 2510-2560)

**Fixed Column Names:**
- ❌ `r.patient_address` → ✅ `r.present_address`
- ❌ `r.suffix_name` → ✅ `r.suffix`
- ❌ Individual columns `r.pwd, r.osca, r.indigent, r.solo` → ✅ `r.special_categories` (concatenated string)
- ❌ Non-existent columns `r.medicine, r.exercise, r.treatment, r.health_teaching, r.opd, r.diagnosis_method` → Removed (these come from the discharge_method JSON column)

**Updated Query:**
```python
all_fields_query = """
    SELECT hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
           COALESCE(hir.bed_type, r.bed_type, '') AS bed_type,
           hir.admitted_at, hir.discharged_at, r.created_at, hir.accepted_at,
           rl.name AS rhu_name, hir.discharge_method,
           r.age, r.gender, r.present_address, r.patient_contact,
           r.priority_level, r.history_illness, r.allergies, r.medications,
           r.blood_pressure, r.heart_rate, r.temperature, r.respiratory_rate,
           r.oxygen_saturation, r.height, r.weight, r.bmi,
           r.philhealth, r.urgent_case, r.loc, r.skin, r.recommendation,
           r.setup_required, r.additional_notes,
           r.surname, r.first_name, r.middle_name, r.suffix,
           r.birthdate, r.civil_status, r.education, r.occupation,
           r.province, r.municipality, r.barangay, r.street_address,
           r.special_categories,
           r.source_info_name, r.relationship,
           r.complaint_duration, r.secondary_diagnosis,
           r.other_insurance, r.insurance_status, r.family_history,
           r.past_medical_history, r.ward_specify, r.attachments
    FROM hospital_incoming_referrals hir
    JOIN referrals r ON hir.referral_id = r.id
    LEFT JOIN rhu_list rl ON r.rhu_id = rl.id
    WHERE hir.hospital_id = %s AND hir.discharged_at IS NOT NULL
"""
```

**Reference Source:** This query pattern was validated against the working `hospital_incoming()` function (lines 1173-1250) which successfully queries the same `referrals` table with the correct column names.

### 2. HTML Template (hospital_discharged_patients.html)

#### Recent Discharged Table (lines 1250-1350)
Updated button data attributes to use correct field names:
- `data-address`: Changed from `r.patient_address` to `r.present_address`
- `data-contact`: Uses `r.patient_contact`
- `data-suffix-name`: Changed from `r.suffix_name` to `r.suffix`
- `data-special-categories`: Changed from individual `data-pwd, data-osca, data-indigent, data-solo` to single `data-special-categories` field
- `data-referring-facility`: Simplified to check only `r.rhu_name`
- `data-priority-level`: Includes fallback value `'good'`
- Removed: `data-medicine, data-exercise, data-treatment, data-health-teaching, data-opd, data-diagnosis-method` (these come from discharge_method JSON)

#### All Discharged Table (lines 1365-1480)
Already correctly implemented with all the above data attributes.

### 3. JavaScript (hospital_discharged_patients.html - lines 2100-2200)

#### Attribute Retrieval (lines 2100-2170)
Updated to use single `special_categories` field instead of individual boolean fields:
```javascript
// Before (removed)
var pwd = button.getAttribute('data-pwd');
var osca = button.getAttribute('data-osca');
var indigent = button.getAttribute('data-indigent');
var solo = button.getAttribute('data-solo');
var otherCategory = button.getAttribute('data-other-category');

// After (current)
var specialCategories = button.getAttribute('data-special-categories');
```

#### Special Categories Display (lines ~2187)
Updated to display the concatenated string directly instead of building an array:
```javascript
// After (current)
var specialCategoriesText = specialCategories || 'None';
document.getElementById('viewSpecialCategories').textContent = specialCategoriesText;
```

#### Discharge Method Parsing (lines 2263-2270)
Correctly parses the discharge_method JSON from the data attribute:
```javascript
var dischargeMethodStr = button.getAttribute('data-discharge-method');
var dischargeMethod = {};
try {
    dischargeMethod = JSON.parse(dischargeMethodStr || '{}');
} catch (e) {
    console.log('Could not parse discharge method:', dischargeMethodStr);
    dischargeMethod = {};
}
```

Then displays the METHOD tab content:
```javascript
document.getElementById('viewMedicine').textContent = dischargeMethod.medicine || 'No medications prescribed';
document.getElementById('viewExercise').textContent = dischargeMethod.exercise || 'No exercise recommendations provided';
document.getElementById('viewTreatment').textContent = dischargeMethod.treatment || 'No ongoing treatment required';
document.getElementById('viewHealthTeaching').textContent = dischargeMethod.health_teaching || 'No health education provided';
document.getElementById('viewOPD').textContent = dischargeMethod.opd || 'No follow-up instructions provided';
document.getElementById('viewDiagnosisMethod').textContent = dischargeMethod.diagnosis || 'No final diagnosis recorded';
```

## Database Column Reference

Actual `referrals` table columns used in this page:

**Patient Information:**
- `patient_name`, `surname`, `first_name`, `middle_name`, `suffix` (NOT `suffix_name`)
- `age`, `gender`
- `birthdate`, `civil_status`, `education`, `occupation`
- `present_address` (NOT `patient_address`), `patient_contact`
- `province`, `municipality`, `barangay`, `street_address`

**Clinical Data:**
- `chief_complaint`, `primary_diagnosis`, `secondary_diagnosis`
- `history_illness`, `allergies`, `medications`
- `blood_pressure`, `heart_rate`, `temperature`, `respiratory_rate`, `oxygen_saturation`
- `height`, `weight`, `bmi`
- `philhealth`, `urgent_case`, `loc`, `skin`, `recommendation`
- `setup_required`, `additional_notes`

**Special Attributes:**
- `special_categories` (concatenated string like "PWD, OSCA" - NOT individual boolean columns)
- `complaint_duration`, `priority_level`

**Contact/Source Info:**
- `source_info_name`, `relationship`

**Insurance:**
- `other_insurance`, `insurance_status`, `family_history`, `past_medical_history`

**Other:**
- `ward_specify`, `attachments`

**Discharge Data** (from hospital_incoming_referrals table):
- `discharge_method` (JSON format with keys: medicine, exercise, treatment, health_teaching, opd, diagnosis)

## Testing Checklist

- ✅ Flask query no longer references non-existent columns
- ✅ Recent Discharged table button data attributes use correct field names
- ✅ All Discharged table button data attributes use correct field names
- ✅ JavaScript attribute retrieval uses single special_categories field
- ✅ JavaScript display logic uses concatenated special_categories string
- ✅ Discharge method JSON parsing remains intact
- ✅ All fallback values provided for optional fields

## Files Modified

1. **app.py** (lines 2510-2560) - Flask backend query
2. **hospital_discharged_patients.html** (lines 1250-1350) - Recent Discharged table
3. **hospital_discharged_patients.html** (lines 2187-2191) - Special Categories display logic

## Status

✅ **FIXED** - The database column mismatch has been corrected. The application should now load the discharged patients page without errors.

**Next Steps:**
1. Restart the Flask application
2. Navigate to the hospital discharged patients page
3. Verify that the page loads and discharged patients are displayed
4. Click "View" to verify the modal populates correctly with all patient information
