-- API keys for programmatic access without Supabase sign-in
create table public.api_keys (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  name text not null default 'API Key',
  key_prefix text not null,
  key_hash text not null unique,
  created_at timestamptz default now() not null,
  last_used_at timestamptz,
  revoked_at timestamptz
);

create index api_keys_key_hash_active_idx
  on public.api_keys (key_hash)
  where revoked_at is null;

create index api_keys_user_id_idx on public.api_keys (user_id);

alter table public.api_keys enable row level security;

grant all on public.api_keys to service_role;
