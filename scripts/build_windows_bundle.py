#!/usr/bin/env python3
"""Build a clean Windows release ZIP with regenerated Course Packages.

The ZIP contains the full app source, Supabase schema migration, current course
packages and run.bat. Local credentials, databases, caches and installed
dependencies are deliberately excluded.
"""
from __future__ import annotations

import os
import stat
import subprocess
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "CareerOS-Academy-Windows.zip"
ARCHIVE_ROOT = "CareerOS-Academy"
EXCLUDED_DIRS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".tox", "dist", "build", "playwright-report",
    "test-results", "coverage", ".next", ".idea", ".vscode",
}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".db", ".sqlite", ".sqlite3", ".log"}


def excluded(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    if any(part in EXCLUDED_DIRS for part in relative.parts):
        return True
    name = path.name.lower()
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return True
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    if path == OUTPUT:
        return True
    return False


def main() -> int:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "backend")
    builder = ROOT / "scripts" / "rebuild_course_packages.py"
    subprocess.run([sys.executable, str(builder)], cwd=ROOT, env=env, check=True)
    subprocess.run([sys.executable, str(builder), "--check"], cwd=ROOT, env=env, check=True)

    migration = ROOT / "supabase" / "migrations" / "0001_platform_core.sql"
    if not migration.is_file():
        raise SystemExit("Supabase database migration is missing.")
    if not (ROOT / "DATABASE_SETUP_RU.md").is_file():
        raise SystemExit("DATABASE_SETUP_RU.md is missing.")
    packages = sorted((ROOT / "packages").glob("*.zip"))
    if len(packages) != 8:
        raise SystemExit(f"Expected 8 generated Course Package ZIPs, found {len(packages)}.")

    files = sorted(
        p for p in ROOT.rglob("*")
        if p.is_file() and not excluded(p)
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUTPUT, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            arcname = f"{ARCHIVE_ROOT}/{path.relative_to(ROOT).as_posix()}"
            info = ZipInfo(arcname, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)

    with ZipFile(OUTPUT, "r") as archive:
        names = set(archive.namelist())
        required = {
            f"{ARCHIVE_ROOT}/run.bat",
            f"{ARCHIVE_ROOT}/.env.example",
            f"{ARCHIVE_ROOT}/DATABASE_SETUP_RU.md",
            f"{ARCHIVE_ROOT}/supabase/migrations/0001_platform_core.sql",
        }
        missing = sorted(required - names)
        if missing:
            raise SystemExit(f"Release ZIP is missing required files: {missing}")
        if any(name.endswith("/.env") or "/.env.local" in name for name in names):
            raise SystemExit("Release ZIP unexpectedly contains a local environment file.")
        packaged_courses = [name for name in names if name.startswith(f"{ARCHIVE_ROOT}/packages/") and name.endswith(".zip")]
        if len(packaged_courses) != 8:
            raise SystemExit(f"Release ZIP contains {len(packaged_courses)} course archives, expected 8.")

    print(f"Built {OUTPUT.name}: {OUTPUT.stat().st_size:,} bytes")
    print("Included: Windows launcher, Supabase PostgreSQL migration, 8 current course archives and full source.")
    print("Excluded: .env secrets, local databases, .git, virtual environments, node_modules and caches.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
