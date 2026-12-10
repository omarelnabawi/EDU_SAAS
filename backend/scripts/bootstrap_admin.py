"""Create the FIRST admin, once (002 US1, T016, research R-7).

There is no HTTP bootstrap. Run from `backend/`:

    uv run python -m scripts.bootstrap_admin --user-id <auth uuid> --email <email>

In dev mode the auth uuid of an email is deterministic, so `--email` alone works:

    uv run python -m scripts.bootstrap_admin --email admin@example.com --dev

Connects with BOOTSTRAP_DATABASE_URL (falls back to DATABASE_URL). Refuses if any
admin already exists; more admins are granted from the admin UI.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
import uuid

from app.core.db import Database
from app.core.settings import Settings
from app.modules.admin.service import BootstrapRefused, bootstrap_first_admin


def dev_user_id(email: str) -> uuid.UUID:
    """Same rule as POST /api/v1/dev/login."""
    return uuid.uuid5(uuid.NAMESPACE_URL, f"edu-saas:{email.lower()}")


def describe(url: str) -> str:
    """Database target without credentials, e.g. `postgresql+psycopg://…@host:5432/db`."""
    scheme, _, rest = url.partition("://")
    return f"{scheme}://…@{rest.split('@', 1)[1]}" if "@" in rest else url


async def run(user_id: uuid.UUID, email: str, *, dev: bool) -> int:
    settings = Settings()
    if dev and (settings.is_production or settings.auth_mode != "dev"):
        print("refused: --dev is only for APP_ENV=dev and AUTH_MODE=dev", file=sys.stderr)
        return 2
    if settings.bootstrap_database_url:
        settings = settings.model_copy(update={"database_url": settings.bootstrap_database_url})
    print(f"target database: {describe(settings.database_url)}")
    database = Database(settings)
    try:
        async with database.session() as session:
            try:
                await bootstrap_first_admin(session, user_id=user_id, email=email)
                await session.commit()
            except BootstrapRefused as exc:
                await session.rollback()
                print(f"refused: {exc}", file=sys.stderr)
                return 2
    finally:
        await database.dispose()
    print(f"first admin created: {email} ({user_id})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="create the first admin (one time)")
    parser.add_argument("--email", required=True)
    parser.add_argument("--user-id", type=uuid.UUID, default=None)
    parser.add_argument(
        "--dev", action="store_true", help="derive the user id like the dev login does"
    )
    args = parser.parse_args(argv)
    if args.user_id is None and not args.dev:
        parser.error("give --user-id (Supabase auth user id) or --dev")
    user_id = args.user_id or dev_user_id(args.email)
    return asyncio.run(run(user_id, args.email, dev=args.dev))


if __name__ == "__main__":
    raise SystemExit(main())
