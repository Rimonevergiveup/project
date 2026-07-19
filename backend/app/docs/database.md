# Database Schema

Finder database uses Supabase PostgreSQL with `pgvector` extensions enabled.

## Tables

### 1. profiles
- `id` (UUID, PK) -> Links to Supabase Auth user table
- `username` (text)
- `email` (text)
- `avatar_url` (text, nullable)

### 2. lost_reports
- `id` (UUID, PK)
- `reporter_id` (UUID, FK profiles)
- `title` (text)
- `description` (text)
- `description_embedding` (vector(384)) -> Sentence-BERT embeddings
- `face_embedding` (vector(512)) -> ArcFace embeddings

### 3. found_reports
- `id` (UUID, PK)
- `reporter_id` (UUID, FK profiles)
- `title` (text)
- `description` (text)
- `description_embedding` (vector(384))
- `face_embedding` (vector(512))

### 4. matches
- `id` (UUID, PK)
- `lost_report_id` (UUID, FK lost_reports)
- `found_report_id` (UUID, FK found_reports)
- `similarity_score` (float)
- `is_confirmed` (boolean)
