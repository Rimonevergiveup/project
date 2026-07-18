-- =====================================================
-- FINAL SETUP - Run this ONE file in Supabase SQL Editor
-- =====================================================

-- 1. Enable pgvector extension (for AI face search)
create extension if not exists vector with schema extensions;

-- 2. Create users table (with profileImageUrl)
create table if not exists public.users (
  id uuid references auth.users not null primary key,
  uid text unique not null,
  email text not null,
  "fullName" text,
  "phoneNumber" text,
  district text,
  "profileImageUrl" text,
  "createdAt" timestamp with time zone default timezone('utc'::text, now()) not null
);

-- 3. Enable RLS for users
alter table public.users enable row level security;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'users'
      AND p.polname = 'Users can read all users'
  ) THEN
    CREATE POLICY "Users can read all users"
      ON public.users
      FOR SELECT
      USING (true);
  END IF;
END
$$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'users'
      AND p.polname = 'Users can update own data'
  ) THEN
    CREATE POLICY "Users can update own data"
      ON public.users
      FOR UPDATE
      TO authenticated
      USING ((SELECT auth.uid()) = id);
  END IF;
END
$$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'users'
      AND p.polname = 'Users can insert own data'
  ) THEN
    CREATE POLICY "Users can insert own data"
      ON public.users
      FOR INSERT
      TO authenticated
      WITH CHECK ((SELECT auth.uid()) = id);
  END IF;
END
$$;

-- 4. Create posts table (with AI columns)
create table if not exists public.posts (
  id uuid default gen_random_uuid() primary key,
  type text not null,
  name text not null,
  age text,
  gender text,
  date text,
  location text not null,
  phone text,
  description text,
  "imageUrl" text,
  "authorId" uuid references auth.users not null,
  "supportCount" integer default 0,
  supporters text[] default array[]::text[],
  "createdAt" timestamp with time zone default timezone('utc'::text, now()) not null,
  face_embedding vector(512),
  nlp_keywords text[],
  ai_processed boolean default false,
  ai_processed_at timestamp with time zone,
  deleted_at timestamp with time zone
);

-- 5. Enable RLS for posts
alter table public.posts enable row level security;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'posts'
      AND p.polname = 'Anyone can read posts'
  ) THEN
    CREATE POLICY "Anyone can read posts"
      ON public.posts
      FOR SELECT
      USING (true);
  END IF;
END
$$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'posts'
      AND p.polname = 'Authenticated users can create posts'
  ) THEN
    CREATE POLICY "Authenticated users can create posts"
      ON public.posts
      FOR INSERT
      TO authenticated
      WITH CHECK ((auth.jwt() ->> 'role') = 'authenticated' OR auth.role() = 'authenticated');
  END IF;
END
$$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'posts'
      AND p.polname = 'Authors can update posts'
  ) THEN
    CREATE POLICY "Authors can update posts"
      ON public.posts
      FOR UPDATE
      TO authenticated
      USING ((SELECT auth.uid()) = "authorId");
  END IF;
END
$$;

-- 6. Create notifications table (with match data)
create table if not exists public.notifications (
  id uuid default gen_random_uuid() primary key,
  user_id uuid references auth.users not null,
  title text not null,
  body text not null,
  data jsonb, -- Store match details, contact info, etc.
  is_read boolean default false,
  notification_type text, -- match_found, match_confirmed, match_rejected, report_updated, system
  match_id uuid, -- References person_matches or document_matches
  match_type text, -- person or document
  "createdAt" timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Partial unique index for upsert deduplication (only when match_id is set)
create unique index if not exists idx_notifications_user_match_type
  on public.notifications (user_id, match_id, notification_type)
  where match_id is not null;

-- 7. Enable RLS for notifications
alter table public.notifications enable row level security;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'notifications'
      AND p.polname = 'Users can view their own notifications'
  ) THEN
    CREATE POLICY "Users can view their own notifications"
      ON public.notifications
      FOR SELECT
      TO authenticated
      USING ((SELECT auth.uid()) = user_id);
  END IF;
END
$$;

-- 8. Create storage bucket
insert into storage.buckets (id, name, public)
values ('finder-images', 'finder-images', true)
on conflict (id) do nothing;

-- 9. Create storage policies
drop policy if exists "Allow public view access" on storage.objects;
drop policy if exists "Allow authenticated uploads" on storage.objects;
drop policy if exists "Allow authenticated updates" on storage.objects;
drop policy if exists "Allow authenticated deletes" on storage.objects;

create policy "Allow public view access" on storage.objects for select to anon, authenticated using (bucket_id = 'finder-images');
create policy "Allow authenticated uploads" on storage.objects for insert to authenticated with check (bucket_id = 'finder-images');
create policy "Allow authenticated updates" on storage.objects for update to authenticated using (bucket_id = 'finder-images');
create policy "Allow authenticated deletes" on storage.objects for delete to authenticated using (bucket_id = 'finder-images');

-- 9.5 Create failed_ai_processing table for retry mechanism
create table if not exists public.failed_ai_processing (
  id uuid default gen_random_uuid() primary key,
  post_id uuid references public.posts(id) not null,
  image_url text not null,
  description text,
  type text not null,
  name text not null,
  age text,
  gender text,
  location text,
  phone text,
  author_id uuid references auth.users not null,
  retry_count integer default 0,
  error_message text,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  last_retry_at timestamp with time zone
);

-- Enable RLS for failed_ai_processing
alter table public.failed_ai_processing enable row level security;

create policy "Service role can manage failed processing" 
  on public.failed_ai_processing 
  for all 
  to service_role 
  using (true) 
  with check (true);

-- 9.6 Create post_matches table for AI matches and chat
-- Stores matches between lost and found posts for contact sharing
create table if not exists public.post_matches (
  id uuid default gen_random_uuid() primary key,
  post_id_1 uuid references public.posts(id) not null,
  post_id_2 uuid references public.posts(id) not null,
  user_id_1 uuid references auth.users not null,
  user_id_2 uuid references auth.users not null,
  match_score float not null, -- AI match score (0-1)
  face_similarity float, -- Face match score
  nlp_similarity float, -- Text/NLP match score
  status text default 'pending', -- pending, confirmed, rejected
  user_1_contact_shared boolean default false,
  user_2_contact_shared boolean default false,
  chat_enabled boolean default false,
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  updated_at timestamp with time zone default timezone('utc'::text, now()) not null,
  unique(post_id_1, post_id_2)
);

-- Enable RLS for post_matches
alter table public.post_matches enable row level security;

-- Users can view their own matches
create policy "Users can view their own matches"
  on public.post_matches
  for select
  to authenticated
  using (user_id_1 = auth.uid() or user_id_2 = auth.uid());

-- Service role can manage all matches (for AI backend)
create policy "Service role can manage matches"
  on public.post_matches
  for all
  to service_role
  using (true)
  with check (true);

-- 9.7 Create person_matches table (used by live MatchRepository code path)
-- Stores AI match results between lost and found person reports.
-- NOTE: This differs from post_matches above — the live code targets this table.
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

-- Enable RLS for person_matches
alter table public.person_matches enable row level security;

-- Users can view matches for their own posts
create policy "Users can view their own person matches"
  on public.person_matches
  for select
  to authenticated
  using (
    lost_post_id in (select id from public.posts where "authorId" = auth.uid())
    or found_post_id in (select id from public.posts where "authorId" = auth.uid())
  );

-- Service role can manage all person matches (for AI backend)
create policy "Service role can manage person matches"
  on public.person_matches
  for all
  to service_role
  using (true)
  with check (true);

-- Indexes for common lookups
create index idx_person_matches_status on public.person_matches (status);
create index idx_person_matches_lost on public.person_matches (lost_post_id);
create index idx_person_matches_found on public.person_matches (found_post_id);
create index idx_person_matches_final_score on public.person_matches (final_score desc);

-- 10. Create AI face search function
create or replace function match_faces (
  query_embedding vector(512),
  match_threshold float,
  match_count int
)
returns table (id uuid, similarity float, data jsonb)
language sql stable
as $$
  select
    posts.id,
    1 - (posts.face_embedding <=> query_embedding) as similarity,
    jsonb_build_object(
      'type', posts.type,
      'name', posts.name,
      'location', posts.location,
      'imageUrl', posts."imageUrl",
      'description', posts.description,
      'phone', posts.phone,
      'authorId', posts."authorId"
    ) as data
  from posts
  where posts.ai_processed = true
  and 1 - (posts.face_embedding <=> query_embedding) > match_threshold
  order by similarity desc
  limit match_count;
$$;

-- =====================================================
-- ADDITIONAL AI UPDATES (Documents, matches, status column)
-- =====================================================

-- 11. Create documents table if not exists
create table if not exists public.documents (
  id uuid default gen_random_uuid() primary key,
  type text not null, -- lost / found
  doc_type text not null, -- NID, passport, student_id, etc.
  owner_name text,
  doc_number text,
  location text not null,
  date text,
  phone text,
  description text,
  "imageUrl" text,
  "authorId" uuid references auth.users not null,
  "supportCount" integer default 0,
  supporters text[] default array[]::text[],
  "createdAt" timestamp with time zone default timezone('utc'::text, now()) not null,
  nlp_keywords text[],
  ai_processed boolean default false,
  ai_processed_at timestamp with time zone,
  status text default 'published',
  deleted_at timestamp with time zone
);

-- Enable RLS for documents
alter table public.documents enable row level security;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'documents'
      AND p.polname = 'Anyone can read documents'
  ) THEN
    CREATE POLICY "Anyone can read documents"
      ON public.documents
      FOR SELECT
      USING (true);
  END IF;
END
$$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'documents'
      AND p.polname = 'Authenticated users can create documents'
  ) THEN
    CREATE POLICY "Authenticated users can create documents"
      ON public.documents
      FOR INSERT
      TO authenticated
      WITH CHECK ((auth.jwt() ->> 'role') = 'authenticated' OR auth.role() = 'authenticated');
  END IF;
END
$$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'documents'
      AND p.polname = 'Authors can update documents'
  ) THEN
    CREATE POLICY "Authors can update documents"
      ON public.documents
      FOR UPDATE
      TO authenticated
      USING ((SELECT auth.uid()) = "authorId");
  END IF;
END
$$;

-- 12. Create document_matches table if not exists
create table if not exists public.document_matches (
  id uuid default gen_random_uuid() primary key,
  doc_id_1 uuid references public.documents(id) not null,
  doc_id_2 uuid references public.documents(id) not null,
  user_id_1 uuid references auth.users not null,
  user_id_2 uuid references auth.users,
  match_score float not null,
  nlp_similarity float,
  status text default 'pending',
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  unique(doc_id_1, doc_id_2)
);

-- Enable RLS for document_matches
alter table public.document_matches enable row level security;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'document_matches'
      AND p.polname = 'Users can view their own document matches'
  ) THEN
    CREATE POLICY "Users can view their own document matches"
      ON public.document_matches
      FOR SELECT
      TO authenticated
      USING (user_id_1 = auth.uid() or user_id_2 = auth.uid());
  END IF;
END
$$;

-- Service role can manage all document matches (for AI backend)
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'document_matches'
      AND p.polname = 'Service role can manage document matches'
  ) THEN
    CREATE POLICY "Service role can manage document matches"
      ON public.document_matches
      FOR ALL
      TO service_role
      USING (true)
      WITH CHECK (true);
  END IF;
END
$$;

-- 13. Ensure 'status' column exists in posts and documents
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns 
    WHERE table_schema='public' AND table_name='posts' AND column_name='status'
  ) THEN
    ALTER TABLE public.posts ADD COLUMN status text default 'published';
  END IF;
END
$$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns 
    WHERE table_schema='public' AND table_name='documents' AND column_name='status'
  ) THEN
    ALTER TABLE public.documents ADD COLUMN status text default 'published';
  END IF;
END
$$;

-- =====================================================
-- PETS UPDATES
-- =====================================================

-- 14. Create pets table
create table if not exists public.pets (
  id uuid default gen_random_uuid() primary key,
  type text not null, -- lost / found
  name text,
  pet_type text not null, -- dog, cat, bird, etc.
  breed text,
  color text,
  gender text,
  location text not null,
  date text,
  phone text,
  description text,
  "imageUrl" text,
  "authorId" uuid references auth.users not null,
  "supportCount" integer default 0,
  supporters text[] default array[]::text[],
  "createdAt" timestamp with time zone default timezone('utc'::text, now()) not null,
  nlp_keywords text[],
  ai_processed boolean default false,
  ai_processed_at timestamp with time zone,
  status text default 'published',
  deleted_at timestamp with time zone
);

-- Enable RLS for pets
alter table public.pets enable row level security;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'pets'
      AND p.polname = 'Anyone can read pets'
  ) THEN
    CREATE POLICY "Anyone can read pets"
      ON public.pets
      FOR SELECT
      USING (true);
  END IF;
END
$$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'pets'
      AND p.polname = 'Authenticated users can create pets'
  ) THEN
    CREATE POLICY "Authenticated users can create pets"
      ON public.pets
      FOR INSERT
      TO authenticated
      WITH CHECK ((auth.jwt() ->> 'role') = 'authenticated' OR auth.role() = 'authenticated');
  END IF;
END
$$;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'pets'
      AND p.polname = 'Authors can update pets'
  ) THEN
    CREATE POLICY "Authors can update pets"
      ON public.pets
      FOR UPDATE
      TO authenticated
      USING ((SELECT auth.uid()) = "authorId");
  END IF;
END
$$;

-- 15. Create pet_matches table
create table if not exists public.pet_matches (
  id uuid default gen_random_uuid() primary key,
  pet_id_1 uuid references public.pets(id) not null,
  pet_id_2 uuid references public.pets(id) not null,
  user_id_1 uuid references auth.users not null,
  user_id_2 uuid references auth.users,
  match_score float not null,
  nlp_similarity float,
  status text default 'pending',
  created_at timestamp with time zone default timezone('utc'::text, now()) not null,
  unique(pet_id_1, pet_id_2)
);

-- Enable RLS for pet_matches
alter table public.pet_matches enable row level security;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'pet_matches'
      AND p.polname = 'Users can view their own pet matches'
  ) THEN
    CREATE POLICY "Users can view their own pet matches"
      ON public.pet_matches
      FOR SELECT
      TO authenticated
      USING (user_id_1 = auth.uid() or user_id_2 = auth.uid());
  END IF;
END
$$;

-- Service role can manage all pet matches (for AI backend)
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_policy p
    JOIN pg_catalog.pg_class c ON p.polrelid = c.oid
    JOIN pg_catalog.pg_namespace n ON c.relnamespace = n.oid
    WHERE n.nspname = 'public'
      AND c.relname = 'pet_matches'
      AND p.polname = 'Service role can manage pet matches'
  ) THEN
    CREATE POLICY "Service role can manage pet matches"
      ON public.pet_matches
      FOR ALL
      TO service_role
      USING (true)
      WITH CHECK (true);
  END IF;
END
$$;

-- =====================================================
-- SETUP COMPLETE!
-- =====================================================