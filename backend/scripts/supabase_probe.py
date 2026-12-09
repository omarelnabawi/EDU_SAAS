"""Read-only Supabase/PostgreSQL probe for V1.2 evidence (T001–T004).

Prints no URLs, passwords, or tokens. Usage, from `backend/`:

    uv run python -m scripts.supabase_probe            # all probes
    uv run python -m scripts.supabase_probe --only connect
    uv run python -m scripts.supabase_probe --only roles
    uv run python -m scripts.supabase_probe --only rls
"""

from __future__ import annotations

import argparse
import asyncio
import json
from typing import Any

from app.core.db import Database
from app.core.settings import Settings
from sqlalchemy import text


async def connect_probe(db: Database) -> dict[str, Any]:
    async with db.session() as session:
        one = (await session.execute(text("select 1"))).scalar_one()
        version = (await session.execute(text("show server_version"))).scalar_one()
        user = (await session.execute(text("select current_user"))).scalar_one()
        server_addr = (
            await session.execute(
                text("select coalesce(inet_server_addr()::text, 'local')")
            )
        ).scalar_one()
        repeated = [
            (await session.execute(text("select :value + 1"), {"value": value})).scalar_one()
            for value in range(3)
        ]
    return {
        "select_1": one,
        "parameterized_repeats": repeated,
        "server_version": version,
        "current_user": user,
        "server_addr": server_addr,
    }


async def roles_probe(db: Database) -> dict[str, Any]:
    async with db.session() as session:
        row = (
            await session.execute(
                text(
                    """
                    select
                      current_user as current_user,
                      session_user as session_user,
                      (select rolsuper from pg_roles where rolname = current_user) as is_superuser,
                      (select rolcreatedb from pg_roles where rolname = current_user) as can_createdb,
                      (select rolcreaterole from pg_roles where rolname = current_user) as can_createrole,
                      (select rolbypassrls from pg_roles where rolname = current_user) as bypass_rls,
                      has_schema_privilege(current_user, 'public', 'CREATE') as can_create_in_public,
                      has_database_privilege(current_user, current_database(), 'CREATE') as can_create_db
                    """
                )
            )
        ).mappings().one()

    ddl_allowed = False
    ddl_error: str | None = None
    async with db.session() as session:
        try:
            await session.execute(text("create table public.__edu_ddl_probe (id integer)"))
            await session.rollback()
            ddl_allowed = True
        except Exception as exc:  # noqa: BLE001 - the message is the evidence
            await session.rollback()
            ddl_error = f"{type(exc).__name__}: {str(exc).splitlines()[0]}"

    return {
        **dict(row),
        "ddl_allowed_for_runtime_role": ddl_allowed,
        "ddl_error": ddl_error,
    }


async def rls_probe(db: Database) -> dict[str, Any]:
    async with db.session() as session:
        rows = (
            await session.execute(
                text(
                    """
                    select
                      c.relname as table_name,
                      c.relrowsecurity as rls_enabled,
                      c.relforcerowsecurity as rls_forced,
                      pg_get_userbyid(c.relowner) as owner,
                      (select count(*) from pg_policy p where p.polrelid = c.oid) as policies
                    from pg_class c
                    join pg_namespace n on n.oid = c.relnamespace
                    where n.nspname = 'public' and c.relkind = 'r'
                    order by c.relname
                    """
                )
            )
        ).mappings().all()
    tables = [dict(row) for row in rows]
    return {
        "table_count": len(tables),
        "any_rls_enabled": any(table["rls_enabled"] for table in tables),
        "tables": tables,
    }


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=["connect", "roles", "rls"], default=None)
    args = parser.parse_args()

    settings = Settings()
    db = Database(settings)
    result: dict[str, Any] = {
        "mode": {
            "driver": "psycopg3 (async)",
            "host_kind": "session pooler" if "pooler.supabase.com" in settings.database_url else "other",
            "ssl_required": "sslmode=require" in settings.database_url,
        }
    }
    try:
        if args.only in (None, "connect"):
            result["connect"] = await connect_probe(db)
        if args.only in (None, "roles"):
            result["roles"] = await roles_probe(db)
        if args.only in (None, "rls"):
            result["rls"] = await rls_probe(db)
    finally:
        await db.dispose()

    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
