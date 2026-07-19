"""
Finder — Automatic Database Setup
=================================

Creates every table/column/policy the backend needs that is missing from your
Supabase database (person_matches, notification match columns, chat tables,
realtime publication).

Usage
-----
    python setup_database.py

Requirements
------------
1. ``pip install psycopg2-binary``
2. A ``DATABASE_URL`` entry in ``backend/.env``.

   Get it from the Supabase dashboard:
       Project Settings -> Database -> Connection string -> URI
       (choose "Session pooler" — it works on IPv4 networks)

   It looks like:
       DATABASE_URL=postgresql://postgres.abcdefgh:YOUR-DB-PASSWORD@aws-0-region.pooler.supabase.com:5432/postgres

   NOTE: the password here is your *database* password (set when the project
   was created), NOT the service-role key.

This script is safe to run multiple times — every statement is guarded with
IF NOT EXISTS / policy existence checks.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent          # backend/
PROJECT_ROOT = BASE_DIR.parent                      # repo root
SQL_FILE = PROJECT_ROOT / "FIX_MISSING_TABLES.sql"

# Tables the backend requires at runtime.
REQUIRED_TABLES = [
    "users",
    "posts",
    "documents",
    "notifications",
    "person_matches",
    "document_matches",
    "conversations",
    "messages",
]


def _load_env() -> None:
    """Load backend/.env (and repo-root .env as a fallback)."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("[ERROR] python-dotenv is not installed. Run: pip install python-dotenv")
        sys.exit(1)

    load_dotenv(BASE_DIR / ".env")
    load_dotenv(PROJECT_ROOT / ".env", override=False)


def _get_database_url() -> str:
    url = (os.getenv("DATABASE_URL") or "").strip()

    if url and "your-project-id" not in url and "password@localhost" not in url:
        return url

    print(
        "\n[SETUP NEEDED] No usable DATABASE_URL found.\n"
        "\n"
        "Add this line to  backend\\.env  :\n"
        "\n"
        "    DATABASE_URL=postgresql://postgres.<ref>:<DB-PASSWORD>@<host>.pooler.supabase.com:5432/postgres\n"
        "\n"
        "Where to copy it from:\n"
        "  Supabase dashboard -> Project Settings -> Database\n"
        "  -> Connection string -> URI  (pick 'Session pooler' for IPv4)\n"
        "\n"
        "Then run this script again:  python setup_database.py\n"
    )
    sys.exit(1)


def _connect(database_url: str):
    try:
        import psycopg2
    except ImportError:
        print(
            "[ERROR] psycopg2 is not installed.\n"
            "        Run:  pip install psycopg2-binary\n"
            "        Then: python setup_database.py"
        )
        sys.exit(1)

    try:
        conn = psycopg2.connect(database_url)
        # autocommit so the BEGIN/COMMIT inside the SQL script control the txn
        conn.autocommit = True
        return conn
    except Exception as exc:
        print(
            f"[ERROR] Could not connect to the database:\n        {exc}\n\n"
            "Common causes:\n"
            "  * Wrong database password in DATABASE_URL\n"
            "  * Using the direct 'db.<ref>.supabase.co' host on an IPv4-only\n"
            "    network — use the 'Session pooler' connection string instead\n"
        )
        sys.exit(1)


def _run_sql(conn, sql_text: str) -> None:
    with conn.cursor() as cur:
        cur.execute(sql_text)


def _verify(conn) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            """
        )
        existing = {row[0] for row in cur.fetchall()}

        cur.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'notifications'
            """
        )
        notif_cols = {row[0] for row in cur.fetchall()}

    print("\nVerification")
    print("-" * 46)

    all_ok = True
    for table in REQUIRED_TABLES:
        ok = table in existing
        all_ok = all_ok and ok
        print(f"  [{'OK ' if ok else 'MISSING'}] table  public.{table}")

    for col in ("notification_type", "match_id", "match_type"):
        ok = col in notif_cols
        all_ok = all_ok and ok
        print(f"  [{'OK ' if ok else 'MISSING'}] column notifications.{col}")

    return all_ok


def main() -> None:
    print("Finder — database setup")
    print("=" * 46)

    _load_env()

    if not SQL_FILE.exists():
        print(f"[ERROR] SQL file not found: {SQL_FILE}")
        sys.exit(1)

    database_url = _get_database_url()

    # Never print credentials.
    safe_host = database_url.split("@")[-1].split("/")[0] if "@" in database_url else "?"
    print(f"Connecting to: {safe_host}")

    conn = _connect(database_url)
    print("Connected.\n")

    sql_text = SQL_FILE.read_text(encoding="utf-8")
    print(f"Applying {SQL_FILE.name} ...")
    try:
        _run_sql(conn, sql_text)
        print("Applied successfully.")
    except Exception as exc:
        print(f"[ERROR] Failed while applying SQL:\n        {exc}")
        conn.close()
        sys.exit(1)

    ok = _verify(conn)
    conn.close()

    print("-" * 46)
    if ok:
        print(
            "\nDatabase is ready.\n\n"
            "Next: create one new Found report (same photo / division / age as\n"
            "an existing Lost report) to trigger a match. Watch the backend log\n"
            "for 'Top match ...' and 'Notification Created ...'.\n"
        )
    else:
        print(
            "\nSome objects are still missing (see MISSING above).\n"
            "If 'users' or 'posts' is missing, run FINAL_SETUP.sql in the\n"
            "Supabase SQL editor first, then re-run this script.\n"
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
