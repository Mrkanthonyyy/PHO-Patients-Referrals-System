-- Fix past_medical_history column to TEXT type
ALTER TABLE referrals MODIFY COLUMN past_medical_history TEXT;

-- Verify the change
DESCRIBE referrals;
