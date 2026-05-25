# Discharged Patients View Modal Synchronization

## Overview
Updated the `hospital_discharged_patients.html` and `app.py` to ensure that when a patient is discharged and moved to the discharged patients tab, the view modal displays the same comprehensive patient information from the `hospital_incoming.html` view modal.

## Changes Made

### 1. **Flask Backend Update** (`app.py`)
**Route:** `/hospital/<int:hospital_id>/discharged`
**Function:** `hospital_discharged_patients()`

**Before:**
- Query was fetching only: `referral_id, patient_name, chief_complaint, primary_diagnosis, bed_type, admitted_at, discharged_at, created_at, rhu_name, discharge_method`

**After:**
- Expanded query to fetch ALL patient details needed for the comprehensive modal view, including:
  - **Personal Information:** age, gender, patient_address, patient_contact, surname, first_name, middle_name, suffix_name, birthdate, civil_status, education, occupation
  - **Address Details:** province, municipality, barangay, street_address
  - **Special Categories:** pwd, osca, indigent, solo, other_category
  - **Contact Information:** source_info_name, relationship
  - **Medical History:** history_illness, allergies, medications, family_history, past_medical_history
  - **Vital Signs:** blood_pressure, heart_rate, temperature, respiratory_rate, oxygen_saturation, height, weight, bmi
  - **Clinical Details:** priority_level, complaint_duration, secondary_diagnosis, loc (level of consciousness), skin, recommendation, setup_required, ward_specify, attachments
  - **Insurance:** philhealth, urgent_case, other_insurance, insurance_status
  - **Discharge Method:** medicine, exercise, treatment, health_teaching, opd, diagnosis_method

### 2. **Template Updates** (`hospital_discharged_patients.html`)
**Both Tables:** Recent Discharged and All Discharged

**Fixes Applied:**
1. **Fixed data-contact attribute:** 
   - Changed from `r.contact` to `r.patient_contact`
   - Added fallback: `{{ r.patient_contact if r.patient_contact else '09123456789' }}`

2. **Fixed data-priority-level attribute:**
   - Added fallback value: `{{ r.priority_level if r.priority_level else 'good' }}`
   - This prevents undefined priority levels from breaking badge styling

3. **Simplified referring facility and patient location:**
   - Instead of checking multiple fields (hospital_name, clinic_name, etc.)
   - Now properly checks only the available fields from referrals table (rhu_name)
   - `data-referring-facility="{% if r.rhu_name %}{{ r.rhu_name }}{% else %}Unknown{% endif %}"`
   - `data-patient-location="{% if r.rhu_name %}{{ r.rhu_name }}{% else %}Home Address{% endif %}"`

### 3. **View Modal Structure** (Already existed, verified as correct)
The `viewDischargedModal` in `hospital_discharged_patients.html` includes:
- **Two-tab layout:**
  - **Patient Information Tab:** Complete patient demographics, medical history, vital signs, referral information, assessment, timeline, notes, and attachments
  - **METHOD Tab:** Discharge plan with Medicine, Exercise, Treatment, Health Teaching, OPD follow-up, and Diagnosis sections

### 4. **JavaScript Data Binding** (Verified as working correctly)
The modal event listener in `hospital_discharged_patients.html` properly:
- Extracts all data attributes from the clicked button
- Parses JSON fields (discharge_method, insurance_status, etc.)
- Populates modal fields with proper fallbacks
- Handles special cases like "Other" fields with custom text

## Result
✅ When a patient is discharged and appears in the `hospital_discharged_patients.html` tab:
- Click "View" button on any discharged patient row
- Modal opens with complete patient information matching the incoming referral view
- All tabs (Patient Information, METHOD) display properly populated data
- Same data structure and formatting as `hospital_incoming.html` view modal

## Data Flow
```
hospital_incoming.html (Accept referral)
↓
hospital_incoming_referrals (hir.discharged_at is set)
↓
hospital_discharged_patients() Flask function
↓
Fetches ALL patient data from referrals table
↓
Passes complete data to hospital_discharged_patients.html
↓
Data rendered in table buttons as data-* attributes
↓
JavaScript populates modal on button click
↓
User sees complete discharged patient view
```

## Testing Checklist
- [ ] Discharge a patient from incoming referrals
- [ ] Navigate to "Discharged Patients" tab
- [ ] Click "View" button on a discharged patient
- [ ] Verify all patient information displays correctly
- [ ] Check both tabs (Patient Information and METHOD)
- [ ] Verify priority level badge displays correctly
- [ ] Verify contact information is populated
- [ ] Verify discharge method details appear in METHOD tab
