-- Migration SQL: Add missing columns to referrals table
-- For Hospital Incoming View Modal Display
-- Run this in your MySQL database or import it

-- Add "Other" value columns for dropdown fields
ALTER TABLE referrals ADD COLUMN suffix_other VARCHAR(100) NULL;
ALTER TABLE referrals ADD COLUMN education_other VARCHAR(100) NULL;
ALTER TABLE referrals ADD COLUMN occupation_other VARCHAR(100) NULL;
ALTER TABLE referrals ADD COLUMN extremities_other VARCHAR(255) NULL;
ALTER TABLE referrals ADD COLUMN loc_other VARCHAR(255) NULL;
ALTER TABLE referrals ADD COLUMN recommendation_other TEXT NULL;
ALTER TABLE referrals ADD COLUMN setup_required_other VARCHAR(100) NULL;
ALTER TABLE referrals ADD COLUMN urgent_case_other VARCHAR(100) NULL;
ALTER TABLE referrals ADD COLUMN other_insurance_other VARCHAR(100) NULL;

-- Add reference/insurance columns
ALTER TABLE referrals ADD COLUMN philhealth_id VARCHAR(50) NULL;
ALTER TABLE referrals ADD COLUMN philhealth_status VARCHAR(50) NULL;
ALTER TABLE referrals ADD COLUMN referred_by VARCHAR(100) NULL;
ALTER TABLE referrals ADD COLUMN icd_code VARCHAR(50) NULL;

-- Column Descriptions:
-- suffix_other: Custom value when "Other" selected for suffix (Jr, Sr, II, III, IV, V, Other)
-- education_other: Custom value when "Other" selected for education level
-- occupation_other: Custom value when "Other" selected for occupation
-- extremities_other: Custom description when "Other" selected for skin/extremities condition
-- loc_other: Custom description when "Other" selected for level of consciousness
-- recommendation_other: Custom value when "Other" selected for physician recommendations
-- setup_required_other: Custom value when "Other" selected for setup required
-- urgent_case_other: Custom value when "Other" selected for urgent case
-- other_insurance_other: Custom insurance name when "Other" selected for other insurance
-- philhealth_id: PhilHealth member ID (separate from status field)
-- philhealth_status: PhilHealth status (Contributor, Dependent, Other)
-- referred_by: Actual name of the person who referred the patient
-- icd_code: ICD diagnostic code for the referral
