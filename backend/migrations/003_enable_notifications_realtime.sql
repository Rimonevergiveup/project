-- Migration: Add notifications to the Supabase Realtime publication
--
-- The Flutter app (lib/features/feed/notification_provider.dart) subscribes
-- to postgres_changes on public.notifications to refresh the badge and list
-- live. FINAL_SETUP_CHAT.sql added messages and conversations to the
-- supabase_realtime publication but notifications was never added, so those
-- events silently never fire and the UI only updates on manual refresh.
--
-- Safe to run multiple times.

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
        IF NOT EXISTS (
            SELECT 1 FROM pg_publication_tables
            WHERE pubname = 'supabase_realtime' AND tablename = 'notifications'
        ) THEN
            ALTER PUBLICATION supabase_realtime ADD TABLE public.notifications;
        END IF;
    END IF;
END $$;
