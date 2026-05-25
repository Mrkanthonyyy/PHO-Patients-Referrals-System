-- ============================================
-- CLEANUP: Remove cross-hospital referral visibility
-- ============================================
-- This script removes referrals from hospital_incoming_referrals
-- that were automatically added to ALL hospitals by the old code.
-- 
-- IMPORTANT: Run this ONCE to clean up existing data
-- ============================================

-- Step 1: Backup the table first (optional but recommended)
-- CREATE TABLE hospital_incoming_referrals_backup AS SELECT * FROM hospital_incoming_referrals;

-- Step 2: Delete referrals that were created by RHU users but assigned to ALL hospitals
-- Keep only referrals that were explicitly assigned to a specific hospital
DELETE hir FROM hospital_incoming_referrals hir
INNER JOIN referrals r ON hir.referral_id = r.id
INNER JOIN users u ON r.created_by = u.id
WHERE u.role = 'rhu'
  AND r.hospital_id IS NULL;

-- Step 3: Verify the cleanup
-- This should show only referrals that were explicitly assigned to hospitals
SELECT 
    hir.id,
    hir.hospital_id,
    hir.referral_id,
    r.patient_name,
    r.hospital_id as referral_hospital_id,
    u.role as creator_role,
    hir.assigned_at
FROM hospital_incoming_referrals hir
INNER JOIN referrals r ON hir.referral_id = r.id
INNER JOIN users u ON r.created_by = u.id
ORDER BY hir.assigned_at DESC
LIMIT 20;

-- ============================================
-- DONE! Now each hospital will only see referrals assigned to them
-- ============================================
