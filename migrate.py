"""Create the cnreport tables in mcp/daas.db.

Run:  cd mcp/fd-cn-report && uv run python migrate.py
Idempotent — Base.metadata.create_all only adds missing tables.
"""
from __future__ import annotations

from sqlalchemy import create_engine  # noqa: E402

from cnreport_models import Base  # noqa: E402
from cnreport_database import resolve_database_url  # noqa: E402


def main() -> None:
    url = resolve_database_url()
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    print(f"cnreport tables ensured at backend={url.split(':', 1)[0]} {url}")


if __name__ == "__main__":
    main()
