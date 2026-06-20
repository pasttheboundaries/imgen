"""
Idempotent schema migration for imgen (SQLite, no Alembic).

Run on deploy (safe to run repeatedly):
    .venv/bin/python migrate.py

It ensures every table exists (db.create_all) and adds any columns that were
introduced after the deployed DB was first created. Each step is a no-op when the
schema is already up to date, so it never fails on an already-migrated database.

Currently tracked columns:
  - generations.prompt (TEXT)  -- the prompt used for a generation
"""

from sqlalchemy import inspect, text

from app import create_app
from app.extensions import db


# (table, column, "ADD COLUMN" DDL fragment) tuples, applied if the column is missing.
MIGRATIONS = [
    ("generations", "prompt", "ALTER TABLE generations ADD COLUMN prompt TEXT"),
]


def _columns(inspector, table):
    if table not in inspector.get_table_names():
        return None
    return {col["name"] for col in inspector.get_columns(table)}


def run():
    app = create_app()
    with app.app_context():
        # 1. create any tables that don't exist yet
        db.create_all()

        # 2. add any missing columns
        inspector = inspect(db.engine)
        applied = 0
        for table, column, ddl in MIGRATIONS:
            cols = _columns(inspector, table)
            if cols is None:
                print(f"  [skip] table '{table}' does not exist (created fresh by create_all)")
                continue
            if column in cols:
                print(f"  [ok]   {table}.{column} already present")
                continue
            db.session.execute(text(ddl))
            db.session.commit()
            applied += 1
            print(f"  [add]  {table}.{column} -> applied")

        print(f"Migration done. {applied} column(s) added.")


if __name__ == "__main__":
    run()
