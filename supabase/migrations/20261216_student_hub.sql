-- OPTIONAL Student Hub profile sync (NOT applied; MVP keeps profiles in the browser only).
-- Only for a future explicit opt-in "sync my profile" feature (DPDP Act: consent, purpose limitation, deletion).
create table if not exists public.student_profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  profile jsonb not null default '{}'::jsonb,
  consent_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.student_profiles enable row level security;
create policy "own profile read" on public.student_profiles for select using (auth.uid() = user_id);
create policy "own profile write" on public.student_profiles for insert with check (auth.uid() = user_id);
create policy "own profile update" on public.student_profiles for update using (auth.uid() = user_id);
create policy "own profile delete" on public.student_profiles for delete using (auth.uid() = user_id);
