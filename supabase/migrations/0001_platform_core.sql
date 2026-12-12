-- CareerOS Academy cloud foundation — Supabase PostgreSQL
-- All mutations involving grades, XP, publishing and invitations are server-mediated.
create extension if not exists pgcrypto;
create schema if not exists private;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  display_name text not null default '',
  avatar_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.organizations (
  id uuid primary key default gen_random_uuid(),
  slug text not null unique,
  name text not null,
  owner_user_id uuid not null references auth.users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.organization_memberships (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('owner','student','instructor','course_author','organization_admin')),
  status text not null default 'active' check (status in ('pending','active','suspended','removed')),
  invited_by uuid references auth.users(id),
  joined_at timestamptz,
  created_at timestamptz not null default now(),
  unique (organization_id, user_id)
);
create index if not exists memberships_user_status_idx on public.organization_memberships(user_id,status);
create index if not exists memberships_org_role_idx on public.organization_memberships(organization_id,role,status);

create table if not exists public.invitations (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  email text not null,
  role text not null default 'student' check (role in ('student')),
  status text not null default 'pending' check (status in ('pending','accepted','expired','revoked')),
  invited_by uuid not null references auth.users(id),
  expires_at timestamptz not null,
  accepted_at timestamptz,
  created_at timestamptz not null default now(),
  unique (organization_id,user_id)
);
create index if not exists invitations_org_created_idx on public.invitations(organization_id,created_at desc);

create table if not exists public.courses (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  slug text not null,
  title text not null,
  summary text not null default '',
  level text not null default 'intermediate',
  active_version_id uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (organization_id,slug)
);
create index if not exists courses_org_idx on public.courses(organization_id);

create table if not exists public.course_versions (
  id uuid primary key default gen_random_uuid(),
  course_id uuid not null references public.courses(id) on delete cascade,
  package_id text not null,
  package_version text not null,
  schema_version text not null,
  learning_engine_min_version text not null default '1.0.0',
  manifest_public jsonb not null,
  package_checksum text not null,
  status text not null default 'draft' check (status in ('draft','published','archived')),
  created_by uuid references auth.users(id),
  published_at timestamptz,
  created_at timestamptz not null default now(),
  unique (course_id,package_version)
);
alter table public.courses drop constraint if exists courses_active_version_fk;
alter table public.courses add constraint courses_active_version_fk foreign key (active_version_id) references public.course_versions(id) deferrable initially deferred;
create index if not exists course_versions_course_status_idx on public.course_versions(course_id,status);

create table if not exists public.course_modules (
  id uuid primary key default gen_random_uuid(),
  course_version_id uuid not null references public.course_versions(id) on delete cascade,
  module_key text not null,
  title text not null,
  description text not null default '',
  sort_order integer not null check (sort_order > 0),
  unique(course_version_id,module_key),
  unique(course_version_id,sort_order)
);

create table if not exists public.course_lessons (
  id uuid primary key default gen_random_uuid(),
  course_version_id uuid not null references public.course_versions(id) on delete cascade,
  module_id uuid not null references public.course_modules(id) on delete cascade,
  lesson_key text not null,
  title text not null,
  sort_order integer not null check (sort_order > 0),
  estimated_minutes integer not null default 30,
  learning_outcomes jsonb not null default '[]'::jsonb,
  lesson_content jsonb not null,
  unique(course_version_id,lesson_key),
  unique(module_id,sort_order)
);
create index if not exists course_lessons_version_module_idx on public.course_lessons(course_version_id,module_id,sort_order);

create table if not exists public.course_assets (
  id uuid primary key default gen_random_uuid(),
  course_version_id uuid not null references public.course_versions(id) on delete cascade,
  asset_key text not null,
  media_type text not null,
  content_text text,
  content_bytes bytea,
  sha256 text not null,
  created_at timestamptz not null default now(),
  unique(course_version_id,asset_key)
);

-- Protected answers, SQL expected outputs, BPMN validators and model solutions.
-- No authenticated/anon grants or RLS policies are created for this table.
create table if not exists public.course_assessments (
  id uuid primary key default gen_random_uuid(),
  course_version_id uuid not null references public.course_versions(id) on delete cascade,
  assessment_ref text not null,
  kind text not null check (kind in ('single_choice','multi_select','true_false','matching','ordering','sql_result','bpmn_validator','model_solution','final_exam')),
  protected_data jsonb not null,
  created_at timestamptz not null default now(),
  unique(course_version_id,assessment_ref)
);

create table if not exists public.enrollments (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  course_id uuid not null references public.courses(id) on delete cascade,
  course_version_id uuid not null references public.course_versions(id),
  user_id uuid not null references auth.users(id) on delete cascade,
  status text not null default 'active' check (status in ('active','completed','revoked')),
  enrolled_at timestamptz not null default now(),
  completed_at timestamptz,
  unique(course_version_id,user_id)
);
create index if not exists enrollments_user_status_idx on public.enrollments(user_id,status);

create table if not exists public.block_progress (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  course_version_id uuid not null references public.course_versions(id),
  lesson_key text not null,
  block_id text not null,
  status text not null default 'completed' check (status in ('started','completed')),
  completed_at timestamptz,
  updated_at timestamptz not null default now(),
  unique(user_id,course_version_id,lesson_key,block_id)
);

create table if not exists public.checkpoint_attempts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  course_version_id uuid not null references public.course_versions(id),
  lesson_key text not null,
  block_id text not null,
  assessment_ref text not null,
  selected_option_id text not null,
  correct boolean not null,
  explanation text not null default '',
  created_at timestamptz not null default now()
);
create index if not exists checkpoint_attempts_user_lesson_idx on public.checkpoint_attempts(user_id,course_version_id,lesson_key,created_at desc);

create table if not exists public.lesson_progress (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  course_version_id uuid not null references public.course_versions(id),
  lesson_key text not null,
  status text not null default 'in_progress' check (status in ('not_started','in_progress','completed')),
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  unique(user_id,course_version_id,lesson_key)
);

create table if not exists public.lesson_notes (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  course_version_id uuid not null references public.course_versions(id),
  lesson_key text not null,
  content text not null default '',
  updated_at timestamptz not null default now(),
  unique(user_id,course_version_id,lesson_key)
);

create table if not exists public.practice_submissions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  course_version_id uuid not null references public.course_versions(id),
  lesson_key text not null,
  block_id text not null,
  submission_text text not null,
  status text not null default 'draft' check (status in ('draft','submitted','reviewed','changes_requested')),
  self_review jsonb not null default '{}'::jsonb,
  submitted_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists practice_submissions_user_idx on public.practice_submissions(user_id,course_version_id,lesson_key,updated_at desc);

create table if not exists public.lab_attempts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  course_version_id uuid not null references public.course_versions(id),
  lesson_key text not null,
  block_id text not null,
  lab_type text not null check (lab_type in ('sql','bpmn','api')),
  source_text text not null,
  result_summary jsonb not null default '{}'::jsonb,
  passed boolean not null default false,
  created_at timestamptz not null default now()
);
create index if not exists lab_attempts_user_idx on public.lab_attempts(user_id,course_version_id,lesson_key,created_at desc);

create table if not exists public.course_exam_attempts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  course_version_id uuid not null references public.course_versions(id),
  score integer not null check (score >= 0),
  total integer not null check (total > 0),
  passed boolean not null,
  answers jsonb not null,
  result_details jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.xp_ledger (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users(id) on delete cascade,
  organization_id uuid not null references public.organizations(id) on delete cascade,
  event_key text not null,
  event_type text not null,
  xp integer not null check (xp > 0),
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique(user_id,event_key)
);

create table if not exists public.audit_events (
  id bigint generated always as identity primary key,
  organization_id uuid references public.organizations(id) on delete cascade,
  actor_user_id uuid references auth.users(id),
  event_type text not null,
  target_type text,
  target_id text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create or replace function public.set_updated_at() returns trigger
language plpgsql set search_path = public, pg_temp as $$
begin new.updated_at = now(); return new; end $$;

do $$ declare t text; begin
  foreach t in array array['profiles','organizations','courses','block_progress','lesson_notes','practice_submissions'] loop
    execute format('drop trigger if exists set_updated_at on public.%I',t);
    execute format('create trigger set_updated_at before update on public.%I for each row execute function public.set_updated_at()',t);
  end loop;
end $$;

create or replace function private.is_active_member(org_id uuid)
returns boolean language sql stable security definer set search_path = public, pg_temp as $$
  select exists(select 1 from public.organization_memberships m where m.organization_id=org_id and m.user_id=auth.uid() and m.status='active')
$$;
create or replace function private.is_org_admin(org_id uuid)
returns boolean language sql stable security definer set search_path = public, pg_temp as $$
  select exists(select 1 from public.organization_memberships m where m.organization_id=org_id and m.user_id=auth.uid() and m.status='active' and m.role in ('owner','organization_admin'))
$$;
create or replace function private.has_course_access(version_id uuid)
returns boolean language sql stable security definer set search_path = public, pg_temp as $$
 select exists(
   select 1 from public.course_versions v
   join public.courses c on c.id=v.course_id
   join public.organization_memberships m on m.organization_id=c.organization_id
   where v.id=version_id and m.user_id=auth.uid() and m.status='active'
     and (
       m.role in ('owner','organization_admin','course_author')
       or (
         v.status='published'
         and c.active_version_id=v.id
         and exists(select 1 from public.enrollments e where e.course_version_id=v.id and e.user_id=auth.uid() and e.organization_id=c.organization_id and e.status='active')
       )
     )
 )
$$;
revoke all on function private.is_active_member(uuid) from public;
revoke all on function private.is_org_admin(uuid) from public;
revoke all on function private.has_course_access(uuid) from public;
grant usage on schema private to authenticated;
grant execute on function private.is_active_member(uuid) to authenticated;
grant execute on function private.is_org_admin(uuid) to authenticated;
grant execute on function private.has_course_access(uuid) to authenticated;

-- Published content versions cannot be mutated. Publishing a change creates a new version.
create or replace function public.protect_published_course_version() returns trigger
language plpgsql set search_path=public,pg_temp as $$
begin
  if old.status='published' then
    raise exception 'Published course versions are immutable';
  end if;
  if tg_op='DELETE' then return old; end if;
  return new;
end $$;
drop trigger if exists immutable_course_version_update on public.course_versions;
create trigger immutable_course_version_update before update or delete on public.course_versions
for each row execute function public.protect_published_course_version();

-- Child content rows are immutable once their parent course version is published.
-- This protects the lesson payload even if a future server-side code path is added.
create or replace function public.protect_published_course_content() returns trigger
language plpgsql set search_path=public,pg_temp as $$
declare old_id uuid; new_id uuid;
begin
  if tg_op <> 'INSERT' then old_id:=old.course_version_id; end if;
  if tg_op <> 'DELETE' then new_id:=new.course_version_id; end if;
  if (old_id is not null and exists(select 1 from public.course_versions v where v.id=old_id and v.status='published'))
     or (new_id is not null and exists(select 1 from public.course_versions v where v.id=new_id and v.status='published')) then
    raise exception 'Published course content is immutable; create a new course version';
  end if;
  if tg_op='DELETE' then return old; end if;
  return new;
end $$;
do $$ declare t text; begin
  foreach t in array array['course_modules','course_lessons','course_assets','course_assessments'] loop
    execute format('drop trigger if exists immutable_published_content on public.%I',t);
    execute format('create trigger immutable_published_content before insert or update or delete on public.%I for each row execute function public.protect_published_course_content()',t);
  end loop;
end $$;

-- Profile creation is triggered by Supabase Auth.
create or replace function public.handle_new_auth_user() returns trigger
language plpgsql security definer set search_path=public,pg_temp as $$
begin
  insert into public.profiles(id,email,display_name)
  values(new.id,coalesce(new.email,''),coalesce(new.raw_user_meta_data->>'name',''))
  on conflict(id) do update set email=excluded.email;
  return new;
end $$;
drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert or update of email on auth.users
for each row execute function public.handle_new_auth_user();

-- RLS: authenticated users only see data permitted by membership and ownership.
alter table public.course_assessments enable row level security;
DO $$ DECLARE t text; BEGIN
  FOREACH t IN ARRAY ARRAY['profiles','organizations','organization_memberships','invitations','courses','course_versions','course_modules','course_lessons','course_assets','enrollments','block_progress','checkpoint_attempts','lesson_progress','lesson_notes','practice_submissions','lab_attempts','course_exam_attempts','xp_ledger','audit_events'] LOOP
    EXECUTE format('alter table public.%I enable row level security',t);
  END LOOP;
END $$;

-- Revoke wide default privileges first. Access is explicitly granted below.
revoke all on all tables in schema public from anon, authenticated;
grant select on public.profiles, public.organizations, public.organization_memberships,
  public.courses, public.course_versions, public.course_modules, public.course_lessons,
  public.course_assets, public.enrollments, public.block_progress, public.checkpoint_attempts,
  public.lesson_progress, public.lesson_notes, public.practice_submissions, public.lab_attempts, public.course_exam_attempts, public.xp_ledger,
  public.audit_events to authenticated;
-- Course content is read-only from browsers; all writes are mediated by the API.

create policy profiles_self_select on public.profiles for select to authenticated using (id=auth.uid());
create policy organizations_member_select on public.organizations for select to authenticated using (private.is_active_member(id));
create policy memberships_self_or_admin_select on public.organization_memberships for select to authenticated using (user_id=auth.uid() or private.is_org_admin(organization_id));
create policy invitations_admin_select on public.invitations for select to authenticated using (private.is_org_admin(organization_id));
create policy courses_member_select on public.courses for select to authenticated using (private.is_active_member(organization_id));
create policy course_versions_access_select on public.course_versions for select to authenticated using (private.has_course_access(id));
create policy course_modules_access_select on public.course_modules for select to authenticated using (private.has_course_access(course_version_id));
create policy course_lessons_access_select on public.course_lessons for select to authenticated using (private.has_course_access(course_version_id));
create policy course_assets_access_select on public.course_assets for select to authenticated using (private.has_course_access(course_version_id));
create policy enrollments_self_or_admin_select on public.enrollments for select to authenticated using (user_id=auth.uid() or private.is_org_admin(organization_id));
create policy block_progress_self_select on public.block_progress for select to authenticated using (user_id=auth.uid());
create policy checkpoint_attempts_self_select on public.checkpoint_attempts for select to authenticated using (user_id=auth.uid());
create policy lesson_progress_self_or_org_admin_select on public.lesson_progress for select to authenticated using (
  user_id=auth.uid() or exists(select 1 from public.courses c join public.course_versions v on v.course_id=c.id where v.id=course_version_id and private.is_org_admin(c.organization_id))
);
create policy lesson_notes_self_only on public.lesson_notes for select to authenticated using (user_id=auth.uid());
create policy practice_submissions_self_or_org_admin_select on public.practice_submissions for select to authenticated using (
  user_id=auth.uid() or (
    status in ('submitted','reviewed','changes_requested')
    and exists(select 1 from public.courses c join public.course_versions v on v.course_id=c.id where v.id=course_version_id and private.is_org_admin(c.organization_id))
  )
);
create policy lab_attempts_self_select on public.lab_attempts for select to authenticated using (user_id=auth.uid());
create policy course_exam_attempts_self_select on public.course_exam_attempts for select to authenticated using (user_id=auth.uid());
create policy xp_ledger_self_or_org_admin_select on public.xp_ledger for select to authenticated using (user_id=auth.uid() or private.is_org_admin(organization_id));
create policy audit_admin_select on public.audit_events for select to authenticated using (organization_id is not null and private.is_org_admin(organization_id));

-- The protected assessment table is deliberately outside browser grants and RLS-exposed reads.
revoke all on public.course_assessments from anon, authenticated;

-- No anonymous access is allowed to user data or course content.
