"""Beginner-friendly PostgreSQL initialization and migration script for AccessLearn."""

import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

from app.config import BASE_DIR, get_settings
from app.database import check_database_connection


def main() -> int:
    settings = get_settings()
    print(f"Checking PostgreSQL connection ({settings.database_url_preview})...")
    ok, err = check_database_connection()
    if not ok:
        print(f"ERROR: {err}", file=sys.stderr)
        print(
            "\nMake sure PostgreSQL is running, the 'accesslearn' database exists, "
            "and DATABASE_URL in backend/.env has the right username and password.",
            file=sys.stderr,
        )
        return 1

    alembic_cfg = Config(str(BASE_DIR / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    command.upgrade(alembic_cfg, "head")
    print("PostgreSQL migrations applied successfully (alembic upgrade head).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
