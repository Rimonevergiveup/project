-- Migration: Create person_matches table
-- The backend match_repository.py writes to person_matches with columns:
--   lost_post_id, found_post_id, similarity_score, confidence_level,
--   matched_fields (jsonb), status, final_score, matched_at, confirmed_at, rejected_at
--
-- The existing post_matches table in FINAL_SETUP.sql uses different columns
-- (post_id_1, post_id_2, user_id_1, user_id_2, match_score) and is not used
-- by the live code path. This migration adds the table the code actually targets.

begin;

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

-- Enable RLS
alter table public.person_matches enable row level security;

-- Anyone authenticated can view matches for posts they authored
create policy "Users can view their own person matches"
  on public.person_matches
  for select
  to authenticated
  using (
    lost_post_id in (select id from public.posts where "authorId" = auth.uid())
    or found_post_id in (select id from public.posts where "authorId" = auth.uid())
  );

-- Service role has full access (for AI backend)
create policy "Service role can manage person matches"
  on public.person_matches
  for all
  to service_role
  using (true)
  with check (true);

-- Index for common lookups
create index idx_person_matches_status on public.person_matches (status);
create index idx_person_matches_lost on public.person_matches (lost_post_id);
create index idx_person_matches_found on public.person_matches (found_post_id);
create index idx_person_matches_final_score on public.person_matches (final_score desc);

commit;
