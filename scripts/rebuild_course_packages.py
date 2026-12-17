#!/usr/bin/env python3
"""Build and validate versioned Course Package ZIPs from canonical source folders.

Run with PYTHONPATH=backend:
  python scripts/rebuild_course_packages.py        # regenerate packages/*.zip
  python scripts/rebuild_course_packages.py --check # validate committed ZIPs
"""
from __future__ import annotations

import argparse
import io
import json
import stat
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / "course-packages"
OUTPUT_ROOT = ROOT / "packages"
MAX_ARCHIVE_BYTES = 15 * 1024 * 1024
MAX_RECAP_LENGTH = 180


def package_sources():
    return sorted(
        path for path in SOURCE_ROOT.iterdir()
        if path.is_dir() and (path / "manifest.json").is_file()
    )


def build_archive(package_dir: Path, slug: str, version: str) -> tuple[str, bytes]:
    entries = []
    for path in sorted(package_dir.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Symlinks are not allowed in course packages: {path}")
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.name == ".DS_Store":
            continue
        arcname = path.relative_to(package_dir).as_posix()
        if arcname.startswith("/") or ".." in Path(arcname).parts:
            raise ValueError(f"Unsafe course package path: {arcname}")
        entries.append((arcname, path.read_bytes()))

    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for arcname, content in entries:
            info = ZipInfo(arcname, date_time=(2020, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, content, compress_type=ZIP_DEFLATED, compresslevel=9)

    filename = f"{slug}-{version}.zip"
    raw = buffer.getvalue()
    if len(raw) > MAX_ARCHIVE_BYTES:
        raise ValueError(f"{filename} exceeds the {MAX_ARCHIVE_BYTES} byte upload limit.")
    return filename, raw


def validate_recap_content(parsed: dict, package_name: str) -> int:
    inspected = 0
    for item in parsed["lessons"]:
        lesson = item["lesson"]
        recap_blocks = [block for block in lesson["blocks"] if block["type"] == "recap"]
        if len(recap_blocks) != 1:
            raise ValueError(
                f"{package_name}/{lesson['lesson_id']}: expected one recap block, "
                f"found {len(recap_blocks)}."
            )
        takeaways = recap_blocks[0]["payload"].get("takeaways", [])
        if len(takeaways) != 3:
            raise ValueError(
                f"{package_name}/{lesson['lesson_id']}: expected three recap takeaways."
            )
        for index, value in enumerate(takeaways, start=1):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{lesson['lesson_id']}: recap item {index} is empty.")
            value = value.strip()
            if len(value) > MAX_RECAP_LENGTH:
                raise ValueError(
                    f"{lesson['lesson_id']}: recap item {index} is {len(value)} chars "
                    f"(limit {MAX_RECAP_LENGTH})."
                )
            if value[-1] not in ".!?":
                raise ValueError(
                    f"{lesson['lesson_id']}: recap item {index} does not end with "
                    "sentence punctuation."
                )
        legacy_recap = lesson.get("recap")
        if legacy_recap is not None and legacy_recap != takeaways:
            raise ValueError(
                f"{lesson['lesson_id']}: legacy lesson.recap differs from recap block."
            )
        inspected += 1
    return inspected


def validate_archive(raw: bytes, filename: str) -> tuple[int, str]:
    # Import the production validator so the generated ZIP is checked using
    # the exact same schema, path, protected-resource and assessment rules.
    try:
        from app.course_packages import validate_course_package
    except ImportError as exc:
        raise RuntimeError(
            "Cannot import the production Course Package validator. "
            "Install backend/requirements.txt and set PYTHONPATH=backend."
        ) from exc

    parsed = validate_course_package(raw, MAX_ARCHIVE_BYTES)
    count = validate_recap_content(parsed, filename)
    return count, parsed["checksum"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check",
        action="store_true",
        help="Validate source and ensure committed ZIPs exactly match generated archives.",
    )
    args = parser.parse_args()

    sources = package_sources()
    if not sources:
        raise SystemExit(f"No course package source folders found in {SOURCE_ROOT}.")

    expected: dict[str, bytes] = {}
    total_lessons = 0
    for package_dir in sources:
        manifest = json.loads((package_dir / "manifest.json").read_text(encoding="utf-8"))
        slug = manifest["course"]["slug"]
        version = manifest["package_version"]
        filename, raw = build_archive(package_dir, slug, version)
        lesson_count, checksum = validate_archive(raw, filename)
        expected[filename] = raw
        total_lessons += lesson_count
        print(f"VALID {filename}: {lesson_count} lessons · checksum {checksum[:12]}")

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    actual_paths = {path.name: path for path in OUTPUT_ROOT.glob("*.zip")}
    if args.check:
        missing = sorted(set(expected) - set(actual_paths))
        stale = sorted(set(actual_paths) - set(expected))
        if missing or stale:
            raise SystemExit(
                "Course archive set is out of sync. "
                f"Missing: {missing or 'none'}; stale: {stale or 'none'}."
            )
        mismatched = [
            name for name, raw in expected.items()
            if actual_paths[name].read_bytes() != raw
        ]
        if mismatched:
            raise SystemExit(f"Committed Course Package ZIPs are stale: {mismatched}")
        print(
            f"PASS: {len(expected)} versioned archives and {total_lessons} lessons "
            "match the canonical source."
        )
        return 0

    for path in actual_paths.values():
        if path.name not in expected:
            path.unlink()
    for filename, raw in expected.items():
        (OUTPUT_ROOT / filename).write_bytes(raw)
    print(
        f"BUILT: {len(expected)} versioned archives containing {total_lessons} lessons."
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Course Package build failed: {exc}", file=sys.stderr)
        raise
