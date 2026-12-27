-- Bep Viet: add roles to the existing username/password accounts.
-- Safe to run more than once. Does not change usernames, password hashes, or orders.

ALTER TABLE public.bv_app_users
    ADD COLUMN IF NOT EXISTS role text NOT NULL DEFAULT 'customer';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'bv_app_users_role_check'
          AND conrelid = 'public.bv_app_users'::regclass
    ) THEN
        ALTER TABLE public.bv_app_users
            ADD CONSTRAINT bv_app_users_role_check
            CHECK (role IN ('admin', 'staff', 'customer'));
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM public.bv_app_users
        WHERE username = 'vietnq25'
    ) THEN
        RAISE EXCEPTION 'Không tìm thấy tài khoản vietnq25. Không có thay đổi vai trò nào được áp dụng.';
    END IF;

    UPDATE public.bv_app_users
    SET role = 'admin'
    WHERE username = 'vietnq25';
END
$$;

-- All other existing accounts retain the default customer role.
