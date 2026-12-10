-- Supabase least-privilege roles proposal (V1.2 / T003)
--
-- STATUS: NOT EXECUTED. This file is a proposal for Omar to review and run.
--
-- The current backend credentials use Supabase's `postgres` role, which is
-- not a superuser but has CREATEDB, CREATEROLE, BYPASSRLS, and full DDL/DML
-- rights. That is not least privilege (see verification.md T003 evidence).
--
-- How to use:
--   1. Generate two strong passwords (e.g. `openssl rand -base64 32`).
--   2. Paste this file into the Supabase SQL editor (or psql) and replace the
--      two password placeholders below.
--   3. Run it as the `postgres` role.
--   4. Store the two new URLs only in the untracked `.env`; never commit them.
--
-- IMPORTANT: do not commit a copy of this file with real passwords filled in.
--
-- Resulting roles:
--   app_migrator  LOGIN, owns schema objects, may run DDL (Alembic only).
--   app_backend   LOGIN, DML only (SELECT/INSERT/UPDATE/DELETE), no DDL,
--                 no BYPASSRLS. This is the runtime role.
--
-- After running this file, set in the untracked `.env`:
--   DATABASE_URL           -> app_backend  (runtime API, DML only)
--   MIGRATION_DATABASE_URL -> app_migrator (Alembic only; supported since V1.2)
-- Pooler user names take the form `app_backend.<project-ref>`.

-- 1. Roles ------------------------------------------------------------------
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'app_migrator') then
    create role app_migrator login;
  end if;
  if not exists (select 1 from pg_roles where rolname = 'app_backend') then
    create role app_backend login;
  end if;
end
$$;

-- New roles default to NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS. Do not
-- write "alter role ... nosuperuser" here: on Supabase `postgres` is not a
-- superuser, and PostgreSQL refuses any change to the SUPERUSER attribute
-- ("permission denied to alter role"). Section 7 verifies the flags instead.

-- Replace these placeholders before running. Keep them out of version control.
alter role app_migrator password 'REPLACE_WITH_APP_MIGRATOR_PASSWORD';
alter role app_backend  password 'REPLACE_WITH_APP_BACKEND_PASSWORD';

-- On Supabase, `postgres` is NOT a superuser. It may only ALTER ... OWNER TO
-- app_migrator and ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator if it is a
-- member of app_migrator (PostgreSQL 16+: CREATEROLE alone gives ADMIN, not
-- SET). Without this line steps 3 and 5 fail with "must be able to SET ROLE".
grant app_migrator to postgres;

-- 2. Database and schema access --------------------------------------------
grant connect on database postgres to app_migrator, app_backend;

grant usage, create on schema public to app_migrator;
grant usage on schema public to app_backend;

-- PostgreSQL 15+ already removes this, but be explicit on older projects.
revoke create on schema public from public;
revoke create on schema public from app_backend;

-- 3. Move ownership of the existing objects created by `postgres` -----------
-- (Alembic has only run as `postgres` so far.)
do $$
declare
  obj record;
begin
  for obj in
    select tablename as name from pg_tables where schemaname = 'public'
  loop
    execute format('alter table public.%I owner to app_migrator', obj.name);
  end loop;

  for obj in
    select sequencename as name from pg_sequences where schemaname = 'public'
  loop
    execute format('alter sequence public.%I owner to app_migrator', obj.name);
  end loop;
end
$$;

-- 4. Runtime DML grants (current objects) -----------------------------------
grant select, insert, update, delete on all tables in schema public to app_backend;
grant usage, select on all sequences in schema public to app_backend;

-- 5. Future objects created by migrations -----------------------------------
alter default privileges for role app_migrator in schema public
  grant select, insert, update, delete on tables to app_backend;
alter default privileges for role app_migrator in schema public
  grant usage, select on sequences to app_backend;

-- 5b. Remove leftover Supabase grants from the Data API roles ----------------
-- The V1.2 audit found anon/authenticated still hold TRUNCATE, TRIGGER and
-- REFERENCES on every public table. None is needed; TRUNCATE is destructive.
revoke truncate, trigger, references on all tables in schema public from anon, authenticated;

-- 6. Append-only tables (required by 002 T055) ------------------------------
-- After the 002 migration creates these tables, the runtime role must be able
-- to append and read, but never rewrite history:
--   revoke update, delete on public.admin_audit_log from app_backend;
--   revoke update, delete on public.enrollment_history from app_backend;
-- The broad default privileges above still grant UPDATE/DELETE on future
-- tables, so apply these revokes after each migration that adds an
-- append-only table (or switch mutable grants to an explicit per-table list).
--
-- 002 R-7 / T063: `app_bootstrap` is used ONLY by
-- `python -m scripts.bootstrap_admin` (BOOTSTRAP_DATABASE_URL). It can create the
-- first admin and its audit row, and nothing else. NOT applied yet: Omar runs it
-- (as postgres, with a real password in a local copy) after the 002 migrations:
--
--   create role app_bootstrap login password 'REPLACE_WITH_APP_BOOTSTRAP_PASSWORD'
--     nosuperuser nocreatedb nocreaterole nobypassrls;
--   grant connect on database postgres to app_bootstrap;
--   grant usage on schema public to app_bootstrap;
--   grant select, insert on public.admin_users to app_bootstrap;
--   grant insert on public.admin_audit_log to app_bootstrap;
--   -- The script runs LOCK TABLE admin_users IN EXCLUSIVE MODE, which PostgreSQL
--   -- allows only with UPDATE, DELETE or TRUNCATE; UPDATE is the narrowest:
--   grant update on public.admin_users to app_bootstrap;

-- 7. Verification (read-only; expected output described) --------------------
-- select current_user;                          -- run as app_backend -> app_backend
-- create table public.should_fail(id int);      -- must fail: permission denied
-- select count(*) from public.lessons;          -- must succeed
-- select grantee, privilege_type from information_schema.role_table_grants
--   where table_schema = 'public' and grantee in ('anon', 'authenticated');
--   -- must return 0 rows
-- select rolname, rolsuper, rolcreatedb, rolcreaterole, rolbypassrls
--   from pg_roles where rolname in ('app_migrator', 'app_backend');
--   -- all flags must be false for both roles
