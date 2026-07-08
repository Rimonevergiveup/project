-- 1. Create missing storage buckets
insert into storage.buckets (id, name, public)
values 
  ('lost-persons', 'lost-persons', true),
  ('found-persons', 'found-persons', true),
  ('documents', 'documents', true)
on conflict (id) do nothing;

-- 2. Setup public access policies for new buckets
create policy "Allow public view access for lost-persons" on storage.objects for select to anon, authenticated using (bucket_id = 'lost-persons');
create policy "Allow authenticated uploads for lost-persons" on storage.objects for insert to authenticated with check (bucket_id = 'lost-persons');
create policy "Allow authenticated updates for lost-persons" on storage.objects for update to authenticated using (bucket_id = 'lost-persons');
create policy "Allow authenticated deletes for lost-persons" on storage.objects for delete to authenticated using (bucket_id = 'lost-persons');

create policy "Allow public view access for found-persons" on storage.objects for select to anon, authenticated using (bucket_id = 'found-persons');
create policy "Allow authenticated uploads for found-persons" on storage.objects for insert to authenticated with check (bucket_id = 'found-persons');
create policy "Allow authenticated updates for found-persons" on storage.objects for update to authenticated using (bucket_id = 'found-persons');
create policy "Allow authenticated deletes for found-persons" on storage.objects for delete to authenticated using (bucket_id = 'found-persons');

create policy "Allow public view access for documents" on storage.objects for select to anon, authenticated using (bucket_id = 'documents');
create policy "Allow authenticated uploads for documents" on storage.objects for insert to authenticated with check (bucket_id = 'documents');
create policy "Allow authenticated updates for documents" on storage.objects for update to authenticated using (bucket_id = 'documents');
create policy "Allow authenticated deletes for documents" on storage.objects for delete to authenticated using (bucket_id = 'documents');

-- 3. Fix missing deleted_at columns
DO $$
BEGIN
  -- Add deleted_at to posts if missing
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'posts' AND column_name = 'deleted_at') THEN
    ALTER TABLE public.posts ADD COLUMN deleted_at timestamp with time zone;
  END IF;

  -- Add deleted_at to documents if missing
  IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'documents' AND column_name = 'deleted_at') THEN
    ALTER TABLE public.documents ADD COLUMN deleted_at timestamp with time zone;
  END IF;
  
  -- Add deleted_at to pets if the table exists and column is missing
  IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'pets') AND 
     NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'pets' AND column_name = 'deleted_at') THEN
    ALTER TABLE public.pets ADD COLUMN deleted_at timestamp with time zone;
  END IF;
END
$$;
