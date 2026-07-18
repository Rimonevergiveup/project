-- ============================================================================
-- FIX_MISSING_TABLES.sql
-- Creates every table/column the running backend needs but that is missing
-- from this database (person_matches, notification match columns, chat tables,
-- realtime publication).
--
-- Run this ONCE in the Supabase SQL Editor.
-- Safe to run multiple times (everything is IF NOT EXISTS / guarded).
-- ============================================================================

begin;

-- ---------------------------------------------------------------------------
-- 1. person_matches  (MatchRepository.PERSON_TABLE)
--    This is the table the AI match pipeline writes to. Without it, matches
--    are computed but cannot be saved, so no notification is ever created.
-- ---------------------------------------------------------------------------
create table if not exists public.person_matches (
  id uuid default gen_random_uuid() primary key,
  lost_post_id uuid references public.posts(id) not null,
  found_post_id uuid references public.posts(id) not null,
  similarity_score float not null default 0.0,
  final_score float not null default 0.0,
  confidence_level text default 'Low',
  matched_fields jsonb default '{}'::jsonb,
  status text default 'pending',
  matched_at timestamp with time zone default timezone('utc'::text, now()),
  confirmed_at timestamp with time zone,
  rejected_at timestamp with time zone,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null,
  unique(lost_post_id, found_post_id)
);

alter table public.person_matches enable row level security;

DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE tablename = 'person_matches'
      AND policyname = 'Users can view their own person matches'
  ) THEN
    CREATE POLICY "Users can view their own person matches"
      ON public.person_matches FOR SELECT TO authenticated
      USING (
        lost_post_id in (select id from public.posts where "authorId" = auth.uid())
        or found_post_id in (select id from public.posts where "authorId" = auth.uid())
      );
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_policies
    WHERE tablename = 'person_matches'
      AND policyname = 'Service role can manage person matches'
  ) THEN
    CREATE POLICY "Service role can manage person matches"
      ON public.person_matches FOR ALL TO service_role
      USING (true) WITH CHECK (true);
  END IF;
END $$;

create index if not exists idx_person_matches_status      on public.person_matches (status);
create index if not exists idx_person_matches_lost        on public.person_matches (lost_post_id);
create index if not exists idx_person_matches_found       on public.person_matches (found_post_id);
create index if not exists idx_person_matches_final_score on public.person_matches (final_score desc);


-- ---------------------------------------------------------------------------
-- 2. notifications: match columns + the dedup index used by the upsert in
--    NotificationRepository.create(). Without these the notification insert
--    fails right after a match is saved.
-- ---------------------------------------------------------------------------
alter table public.notifications
  add column if not exists notification_type text,
  add column if not exists match_id uuid,
  add column if not exists match_type text;

-- NOTE: this index must NOT be partial. PostgREST's upsert cannot send an
-- index predicate, so a "where match_id is not null" version is unusable for
-- ON CONFLICT inference (error 42P10). A plain unique index is still safe:
-- Postgres treats NULLs as distinct, so system notifications (match_id NULL)
-- never collide with each other.
drop index if exists public.idx_notifications_user_match_type;

create unique index if not exists idx_notifications_user_match_type
  on public.notifications (user_id, match_id, notification_type);


-- ---------------------------------------------------------------------------
-- 3. Chat tables (conversations + messages)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    match_id UUID NOT NULL,
    user_one UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    user_two UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    UNIQUE(match_id)
);
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;

CREATE TABLE IF NOT EXISTS public.messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    sender_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    message_type TEXT NOT NULL DEFAULT 'TEXT',
    message TEXT,
    image_url TEXT,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()) NOT NULL
);
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='conversations' AND policyname='Participants can view conversations') THEN
    CREATE POLICY "Participants can view conversations" ON public.conversations
      FOR SELECT USING (auth.uid() = user_one OR auth.uid() = user_two);
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='conversations' AND policyname='Users can insert conversations') THEN
    CREATE POLICY "Users can insert conversations" ON public.conversations
      FOR INSERT WITH CHECK (auth.uid() = user_one OR auth.uid() = user_two);
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='messages' AND policyname='Participants can view messages') THEN
    CREATE POLICY "Participants can view messages" ON public.messages
      FOR SELECT USING (
        EXISTS (SELECT 1 FROM public.conversations c
                WHERE c.id = messages.conversation_id
                  AND (c.user_one = auth.uid() OR c.user_two = auth.uid()))
      );
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='messages' AND policyname='Participants can insert messages') THEN
    CREATE POLICY "Participants can insert messages" ON public.messages
      FOR INSERT WITH CHECK (
        auth.uid() = sender_id AND
        EXISTS (SELECT 1 FROM public.conversations c
                WHERE c.id = messages.conversation_id
                  AND (c.user_one = auth.uid() OR c.user_two = auth.uid()))
      );
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE tablename='messages' AND policyname='Participants can update messages') THEN
    CREATE POLICY "Participants can update messages" ON public.messages
      FOR UPDATE USING (
        EXISTS (SELECT 1 FROM public.conversations c
                WHERE c.id = messages.conversation_id
                  AND (c.user_one = auth.uid() OR c.user_two = auth.uid()))
      );
  END IF;
END $$;

commit;


-- ---------------------------------------------------------------------------
-- 4. Realtime: live notification badge + live chat messages
-- ---------------------------------------------------------------------------
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
    IF NOT EXISTS (SELECT 1 FROM pg_publication_tables WHERE pubname='supabase_realtime' AND tablename='notifications') THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.notifications;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_publication_tables WHERE pubname='supabase_realtime' AND tablename='messages') THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.messages;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_publication_tables WHERE pubname='supabase_realtime' AND tablename='conversations') THEN
      ALTER PUBLICATION supabase_realtime ADD TABLE public.conversations;
    END IF;
  END IF;
END $$;


-- ---------------------------------------------------------------------------
-- 5. Force PostgREST to reload its schema cache so the new tables are visible
--    immediately (otherwise you may still see PGRST205 for a minute).
-- ---------------------------------------------------------------------------
NOTIFY pgrst, 'reload schema';
