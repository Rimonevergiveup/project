-- Run this script in your Supabase SQL Editor

-- Enable pgvector extension
create extension if not exists vector
with schema extensions;

-- Create users table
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

-- Enable RLS for users
alter table public.users enable row level security;
create policy "Users can read all users" on public.users for select using (true);
create policy "Users can update own data" on public.users for update using (auth.uid() = id);
create policy "Users can insert own data" on public.users for insert with check (auth.uid() = id);

-- Create posts table (with vector column)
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
  face_embedding vector(512), -- ArcFace uses 512-dimensional embeddings
  nlp_keywords text[],
  ai_processed boolean default false,
  ai_processed_at timestamp with time zone
);

-- Enable RLS for posts
alter table public.posts enable row level security;
create policy "Anyone can read posts" on public.posts for select using (true);
create policy "Authenticated users can create posts" on public.posts for insert with check (auth.role() = 'authenticated');
create policy "Authors can update posts" on public.posts for update using (auth.uid() = "authorId");
-- Service role bypasses RLS, so the FastAPI backend can update the embeddings easily

-- Create notifications table
create table if not exists public.notifications (
  id uuid default gen_random_uuid() primary key,
  user_id uuid references auth.users not null,
  title text not null,
  body text not null,
  "createdAt" timestamp with time zone default timezone('utc'::text, now()) not null
);

-- Enable RLS for notifications
alter table public.notifications enable row level security;
create policy "Users can view their own notifications" on public.notifications for select using (auth.uid() = user_id);

-- Create match_faces RPC for FastAPI AI search
create or replace function match_faces (
  query_embedding vector(512),
  match_threshold float,
  match_count int
)
returns table (
  id uuid,
  similarity float,
  data jsonb
)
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
