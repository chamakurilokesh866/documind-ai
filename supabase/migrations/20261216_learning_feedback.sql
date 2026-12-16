-- Documind v15.1: learning-from-users tables (feedback + consented conversations).
-- Run once in the Supabase SQL editor (or `supabase db push`). Safe to re-run.
-- The app writes with the service-role key from the server only; RLS is
-- enabled with no public policies, so the anon key cannot read or write.
-- All text is PII-scrubbed by the app before insert (rag/learning/pii.py).

create extension if not exists pgcrypto;

create table if not exists public.documind_feedback (
  id            uuid primary key default gen_random_uuid(),
  created_at    timestamptz not null default now(),
  voter         text,                       -- salted hash of user/session, never the raw id
  rating        text not null check (rating in ('up', 'down')),
  reason        text,
  question      text not null,
  question_norm text not null,
  answer        text not null,
  correction    text,                       -- optional user-written better answer
  language      text,
  mode          text,
  agent         text,
  sources       jsonb not null default '[]'::jsonb,   -- [{source, chunk_id}] used for demotion
  consent       boolean not null default false,
  status        text not null default 'auto'
                check (status in ('auto', 'pending', 'approved', 'rejected')),
  reviewed_at   timestamptz,
  constraint documind_feedback_question_len check (char_length(question) <= 8000),
  constraint documind_feedback_answer_len check (char_length(answer) <= 8000),
  constraint documind_feedback_correction_len check (correction is null or char_length(correction) <= 4000)
);

create index if not exists documind_feedback_qnorm_idx on public.documind_feedback (question_norm);
create index if not exists documind_feedback_created_idx on public.documind_feedback (created_at desc);
create index if not exists documind_feedback_pending_idx on public.documind_feedback (status)
  where correction is not null;

create table if not exists public.documind_conversations (
  id          uuid primary key default gen_random_uuid(),
  created_at  timestamptz not null default now(),
  voter       text,
  question    text not null,
  answer      text not null,
  mode        text,
  intent      text,
  language    text,
  agent       text,
  sources     jsonb not null default '[]'::jsonb,
  consent     boolean not null default true check (consent),
  constraint documind_conversations_len check (char_length(question) <= 8000 and char_length(answer) <= 8000)
);

create index if not exists documind_conversations_created_idx on public.documind_conversations (created_at desc);

alter table public.documind_feedback enable row level security;
alter table public.documind_conversations enable row level security;
-- No policies on purpose: only the service role (server) can access these tables.

-- Optional retention: keep consented chat logs for 180 days.
-- delete from public.documind_conversations where created_at < now() - interval '180 days';
revoke all on public.documind_feedback from anon, authenticated;
revoke all on public.documind_conversations from anon, authenticated;
