-- Async remember jobs for URL scraping + Cognee ingestion
create table public.remember_jobs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  url text not null,
  app_name text not null,
  dataset_name text not null,
  status text not null default 'pending'
    check (status in ('pending', 'processing', 'completed', 'failed')),
  error text,
  attempts int not null default 0,
  created_at timestamptz default now() not null,
  started_at timestamptz,
  completed_at timestamptz
);

create index remember_jobs_pending_idx
  on public.remember_jobs (created_at)
  where status = 'pending';

create index remember_jobs_user_id_idx on public.remember_jobs (user_id);

alter table public.remember_jobs enable row level security;

grant all on public.remember_jobs to service_role;
