-- DocuMind AI v16 — chat history sync + shareable read-only links.
--
-- Run once in the Supabase SQL Editor (after supabase/schema.sql).
-- The server talks to these tables through PostgREST with the
-- service-role key (SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY on Render).
-- Without Supabase, chats stay in the browser (localStorage) and share
-- links fall back to a local SQLite file (not persistent on Render).
--
-- owner_key is "u:<user id>" for signed-in users, or "d:<sha256 of the
-- browser's random device key>" for guests; the raw device key is never
-- stored. RLS is enabled with no anon/authenticated policies, so only
-- the server (service role) can read or write.

create table if not exists public.documind_conversations (
  owner_key   text        not null,
  id          text        not null check (id ~ '^[A-Za-z0-9_-]{4,64}$'),
  title       text        not null default 'Untitled chat' check (char_length(title) <= 120),
  turns       jsonb       not null default '[]'::jsonb,
  updated_ms  bigint      not null default 0,
  created_at  timestamptz not null default now(),
  primary key (owner_key, id)
);
create index if not exists documind_conversations_owner_updated
  on public.documind_conversations (owner_key, updated_ms desc);

create table if not exists public.documind_shares (
  id          text        primary key check (id ~ '^[A-Za-z0-9_-]{8,32}$'),
  owner_key   text        not null default 'anon',
  title       text        not null default 'Shared chat' check (char_length(title) <= 120),
  turns       jsonb       not null default '[]'::jsonb,
  created_at  timestamptz not null default now()
);
create index if not exists documind_shares_owner on public.documind_shares (owner_key);

alter table public.documind_conversations enable row level security;
alter table public.documind_shares enable row level security;
revoke all on public.documind_conversations from anon, authenticated;
revoke all on public.documind_shares from anon, authenticated;
grant select, insert, update, delete on public.documind_conversations to service_role;
grant select, insert, update, delete on public.documind_shares to service_role;
