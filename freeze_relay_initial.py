"""Freeze Relay's original Alembic 0001 migration from Git commit aed1d07.

Run from the Relay repository root: python freeze_relay_initial.py

This script doesn't access PostgreSQL and doesn't modify any database.
It creates a backup of 0001_initial.py and only then replaces that file.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

BASELINE_COMMIT = "aed1d07"
INITIAL_MIGRATION = Path("alembic/versions/0001_initial.py")
BACKUP = Path("alembic/versions/0001_initial.py.pre_freeze.bak")

# Later migrations add these tables; none may appear in the original baseline.
LATER_TABLES = {
    "usage_events", "orders", "agent_runs", "agent_steps",
    "approval_requests", "approval_reviewers", "simulated_refunds",
}
BASELINE_REQUIRED = {"tenants", "users", "tickets", "kb_chunks"}


def git(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def main() -> None:
    repo = Path(git("rev-parse", "--show-toplevel")).resolve()
    original = repo / INITIAL_MIGRATION
    backup = repo / BACKUP
    if not original.exists():
        raise RuntimeError(f"Migration not found: {original}")
    if backup.exists():
        raise RuntimeError(f"Backup already exists; refusing to overwrite: {backup}")
    git("cat-file", "-e", f"{BASELINE_COMMIT}^{{commit}}", cwd=repo)

    with TemporaryDirectory(prefix="relay-git-baseline-") as temp:
        wt = Path(temp) / "old_repo"
        try:
            git("worktree", "add", "--detach", str(wt), BASELINE_COMMIT, cwd=repo)
            old_python = r'''
import json
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable, CreateIndex
from app.db.session import Base
import app.models  # register models from historical commit

# The initial model snapshot is used ONCE to generate immutable DDL text.
dialect = postgresql.dialect()
sorted_tables = list(Base.metadata.sorted_tables)
statements = []
for table in sorted_tables:
    statements.append(str(CreateTable(table).compile(dialect=dialect)).strip())
    for index in sorted(table.indexes, key=lambda i: i.name or ""):
        statements.append(str(CreateIndex(index).compile(dialect=dialect)).strip())
print("RELAY_BASELINE_JSON:" + json.dumps({
    "tables": [table.name for table in sorted_tables],
    "statements": statements,
}))
'''
            env = os.environ.copy()
            env.setdefault("DATABASE_URL", "sqlite:///relay_baseline_unused.db")
            process = subprocess.run(
                [sys.executable, "-c", old_python],
                cwd=wt, env=env, check=True, capture_output=True, text=True,
            )
            line = next(
                (line for line in process.stdout.splitlines()
                 if line.startswith("RELAY_BASELINE_JSON:")), None,
            )
            if not line:
                raise RuntimeError(
                    "Couldn't read historical model metadata. "
                    f"stdout={process.stdout!r}, stderr={process.stderr!r}"
                )
            data = json.loads(line.removeprefix("RELAY_BASELINE_JSON:"))
        finally:
            if wt.exists():
                git("worktree", "remove", "--force", str(wt), cwd=repo)

    tables = data["tables"]
    names = set(tables)
    if BASELINE_REQUIRED - names:
        raise RuntimeError(f"Historical snapshot is missing expected tables: {BASELINE_REQUIRED - names}")
    if LATER_TABLES & names:
        raise RuntimeError(
            f"Historical snapshot unexpectedly includes later tables: {LATER_TABLES & names}. "
            "No files were modified."
        )
    if not data["statements"]:
        raise RuntimeError("Historical snapshot contained no schema DDL")

    lines = [
        '"""Frozen Relay baseline schema from Git commit aed1d07.',
        "",
        "Do not import live model metadata into historical Alembic migrations.",
        '"""',
        "from alembic import op",
        "",
        "revision = '0001_initial'",
        "down_revision = None",
        "branch_labels = None",
        "depends_on = None",
        "",
        "",
        "def upgrade():",
        "    conn = op.get_bind()",
    ]
    for sql in data["statements"]:
        lines.append(f"    conn.exec_driver_sql({sql!r})")
    lines.extend(["", "", "def downgrade():"])
    for name in reversed(tables):
        lines.append(f"    op.drop_table({name!r})")
    lines.append("")
    source = "\n".join(lines)
    compile(source, str(INITIAL_MIGRATION), "exec")

    shutil.copy2(original, backup)
    original.write_text(source, encoding="utf-8")
    print(f"SUCCESS: Froze {len(tables)} original tables using {BASELINE_COMMIT}.")
    print("Baseline tables:", ", ".join(tables))
    print("Backup:", backup)
    print("Updated:", original)
    print("No database changes were made.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print("Git/Python subprocess failed:", exc, file=sys.stderr)
        if exc.stderr:
            print(exc.stderr, file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
