-- Rode uma vez no Supabase: SQL Editor → New query → cole e execute.
-- Uma linha por usuário com o progresso (sessões concluídas e revisão espaçada).
create table if not exists public.estado (
  user_id uuid primary key references auth.users(id) on delete cascade,
  dados jsonb not null default '{}'::jsonb,
  atualizado timestamptz not null default now()
);

alter table public.estado enable row level security;

-- Cada pessoa só lê e grava a própria linha.
drop policy if exists "le o proprio estado" on public.estado;
create policy "le o proprio estado" on public.estado
  for select using (auth.uid() = user_id);

drop policy if exists "cria o proprio estado" on public.estado;
create policy "cria o proprio estado" on public.estado
  for insert with check (auth.uid() = user_id);

drop policy if exists "atualiza o proprio estado" on public.estado;
create policy "atualiza o proprio estado" on public.estado
  for update using (auth.uid() = user_id) with check (auth.uid() = user_id);
