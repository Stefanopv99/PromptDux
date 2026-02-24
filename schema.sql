-- Run this in your Supabase SQL editor:
-- Dashboard > SQL Editor > New query

-- Prompt usage tracking table
create table if not exists public.prompt_usage (
  id       uuid primary key default gen_random_uuid(),
  user_id  uuid references auth.users(id) on delete cascade not null,
  date     date not null default current_date,
  count    integer not null default 0,
  unique(user_id, date)
);

-- Enable Row Level Security
alter table public.prompt_usage enable row level security;

-- Policies: users can only see and modify their own rows
create policy "Users can view own usage"
  on public.prompt_usage for select
  using (auth.uid() = user_id);

create policy "Users can insert own usage"
  on public.prompt_usage for insert
  with check (auth.uid() = user_id);

create policy "Users can update own usage"
  on public.prompt_usage for update
  using (auth.uid() = user_id);
