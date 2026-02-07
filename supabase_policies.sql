-- Supabase Row Level Security (RLS) Audit & Hardening
-- Goal: Ensure zero public access to tables. Access is only via Backend (Service Role).

-- 1. Enable RLS on all tables
ALTER TABLE IF EXISTS campaign_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE IF EXISTS prediction_runs ENABLE ROW LEVEL SECURITY;

-- 2. Create "Deny All Public" Policy
-- Prevents anonymous access via Supabase Client (frontend) specific to "anon" key.
CREATE POLICY "Deny Public Access"
ON campaign_runs
FOR ALL
TO anon
USING (false);

CREATE POLICY "Deny Public Access"
ON prediction_runs
FOR ALL
TO anon
USING (false);

-- 3. Allow Service Role (Backend)
-- By default, "service_role" key bypasses RLS, but explicit policies help clarity.
-- Note: Service Role bypasses RLS automatically, so no policy needed typically.
