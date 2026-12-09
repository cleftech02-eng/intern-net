"""Take a verified logical backup of the hosted database.

Writes every row of every table in the public schema to one JSON file, then
re-reads the file and compares per-table row counts. Prints counts and a
checksum only; never prints a connection string or a secret.

Usage:
    python -m scripts.production_backup --out <folder>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from dotenv import dotenv_values
from sqlalchemy import create_engine, text

SENSITIVE_TABLES = {"rate_limit_counters"}  # created by the migration under review


def hosted_url() -> str:
    url = dotenv_values(".env").get("SUPABASE_DATABASE_URL", "").strip()
    if not url:
        raise SystemExit("SUPABASE_DATABASE_URL is not set in .env")
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+pg8000://" + url[len(prefix):]
    return url


def encode(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (UUID, bytes, bytearray)):
        return value.hex() if isinstance(value, (bytes, bytearray)) else str(value)
    return str(value)


def public_tables(conn) -> list[str]:
    rows = conn.execute(
        text(
            "select table_name from information_schema.tables "
            "where table_schema = 'public' and table_type = 'BASE TABLE' "
            "order by table_name"
        )
    ).scalars()
    return list(rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
    args = parser.parse_args()

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = out_dir / f"internnet-production-backup-{stamp}.json"
    manifest_path = out_dir / f"internnet-production-backup-{stamp}.manifest.json"

    engine = create_engine(hosted_url(), connect_args={"ssl_context": True}, pool_pre_ping=True)
    counts: dict[str, int] = {}
    columns: dict[str, list[str]] = {}

    with engine.connect() as conn:
        tables = public_tables(conn)
        payload = {"taken_at_utc": stamp, "schema": "public", "tables": {}}
        for table in tables:
            cols = conn.execute(
                text(
                    "select column_name from information_schema.columns "
                    "where table_schema = 'public' and table_name = :t "
                    "order by ordinal_position"
                ),
                {"t": table},
            ).scalars()
            columns[table] = list(cols)
            rows = conn.execute(text(f'select * from public."{table}"')).mappings().all()
            payload["tables"][table] = [
                {key: encode(value) for key, value in row.items()} for row in rows
            ]
            counts[table] = len(rows)

    backup_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    digest = hashlib.sha256(backup_path.read_bytes()).hexdigest()

    # Verify: re-read the file and compare the counts written to the counts read.
    restored = json.loads(backup_path.read_text(encoding="utf-8"))
    verified = {
        table: len(rows) for table, rows in restored["tables"].items()
    }
    ok = verified == counts

    manifest = {
        "file": backup_path.name,
        "sha256": digest,
        "bytes": backup_path.stat().st_size,
        "tables": counts,
        "columns": columns,
        "counts_reread_match": ok,
        "note": "Logical data backup taken by scripts/production_backup.py. Not a provider restore point.",
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"backup: {backup_path}")
    print(f"manifest: {manifest_path}")
    print(f"sha256: {digest}")
    print(f"bytes: {manifest['bytes']}")
    print(f"tables: {len(counts)}")
    print(f"rows total: {sum(counts.values())}")
    print(f"re-read matches: {ok}")
    for table in ("users", "alembic_version"):
        if table in counts:
            print(f"  {table}: {counts[table]} rows")
    engine.dispose()

    if not ok:
        print("BACKUP VERIFICATION FAILED")
        return 1
    if counts.get("users", 0) == 0:
        print("BACKUP HAS NO USERS: check the connection before any migration")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
