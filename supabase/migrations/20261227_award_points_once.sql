-- Award reward points only once per order.
ALTER TABLE public.bv_app_orders
    ADD COLUMN IF NOT EXISTS points_awarded boolean NOT NULL DEFAULT false;

UPDATE public.bv_app_orders SET points_awarded = true WHERE status = 'Hoàn thành';

CREATE OR REPLACE FUNCTION public.bv_app_award_points_on_completion()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path TO 'public', 'pg_temp'
AS $$
BEGIN
    IF new.status = 'Hoàn thành' AND NOT old.points_awarded THEN
        UPDATE public.bv_app_users
           SET points = points + (new.total / 10000)
         WHERE username = new.username;
        new.points_awarded := true;
    END IF;
    RETURN new;
END;
$$;

DROP TRIGGER IF EXISTS bv_app_orders_award_points ON public.bv_app_orders;
CREATE TRIGGER bv_app_orders_award_points
    BEFORE UPDATE OF status ON public.bv_app_orders
    FOR EACH ROW EXECUTE FUNCTION public.bv_app_award_points_on_completion();
