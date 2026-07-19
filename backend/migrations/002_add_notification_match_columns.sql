-- Migration: Add match-related columns to notifications table
-- The backend NotificationRepository writes notification_type, match_id, match_type
-- and upserts on conflict (user_id, match_id, notification_type).
-- These columns and the unique constraint are missing from the original DDL.

begin;

-- Add match-related columns (nullable for backward compat with existing rows)
alter table public.notifications
  add column if not exists notification_type text,
  add column if not exists match_id uuid,
  add column if not exists match_type text;

-- Add unique constraint for the upsert logic used by NotificationRepository.create()
-- Only applies when match_id is not null (system notifications won't have match_id)
create unique index if not exists idx_notifications_user_match_type
  on public.notifications (user_id, match_id, notification_type)
  where match_id is not null;

commit;
