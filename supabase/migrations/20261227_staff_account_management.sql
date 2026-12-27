-- Add a dedicated account status flag for manual Staff lock/unlock.
-- Keep locked_until exclusively for the existing 5-minute failed-login protection.
ALTER TABLE public.bv_app_users
ADD COLUMN IF NOT EXISTS is_active boolean NOT NULL DEFAULT true;

COMMENT ON COLUMN public.bv_app_users.is_active IS
'Whether the account may sign in; managed by Admin for Staff accounts.';
