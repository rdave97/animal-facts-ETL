#!/usr/bin/env python3
"""
Pull all meowfacts in every language from a local repo clone and dump them
into a single dated JSON file.

Usage:
    python fetch_meowfacts.py
    python fetch_meowfacts.py --repo-path /path/to/meowfacts --output-dir ./out
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_REPO_PATH = SCRIPT_DIR.parent / "meowfacts"
DEFAULT_OUTPUT_DIR = SCRIPT_DIR
LOCALIZATIONS_PATH = Path("src") / "models" / "localizations"
SKIP_FILES = {"index.js", "defaultLanguages.js"}


def _extract_facts_array(content: str) -> list[str]:
    match = re.search(r"const\s+facts\s*=\s*\[(.*?)\];", content, re.DOTALL)
    if not match:
        return []

    # strip trailing comma so json.loads doesn't choke
    body = re.sub(r",\s*$", "", match.group(1).strip())

    try:
        return json.loads(f"[{body}]")
    except json.JSONDecodeError:
        return [m.group(1).replace('\\"', '"') for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', body)]


def _extract_metadata(content: str) -> dict[str, str]:
    fields = {}
    for name in ("langName", "langISO", "langLocale", "langLocaleName"):
        m = re.search(rf'{name}\s*=\s*"([^"]*)"', content)
        if m:
            fields[name] = m.group(1)
    return fields


def parse_localization_file(path: Path) -> dict | None:
    try:
        content = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"Warning: skipping {path.name} — {exc}", file=sys.stderr)
        return None

    meta = _extract_metadata(content)
    facts = _extract_facts_array(content)

    if not meta or not facts:
        print(f"Warning: skipping {path.name} — couldn't parse", file=sys.stderr)
        return None

    iso = meta.get("langISO", "")
    locale = meta.get("langLocale", "")
    name = meta.get("langName", "")
    local_name = meta.get("langLocaleName", "")

    return {
        "code": f"{iso}-{locale}",
        "iso_code": iso,
        "locale": locale,
        "name": name,
        "local_name": local_name,
        "full_name": f"{name} ({local_name})",
        "fact_count": len(facts),
        "facts": facts,
    }


_REQUIRED_FACT_KEYS = {
    "id", "language_code", "language_name", "language_iso",
    "language_locale", "language_full_name", "fact_index", "text",
}


def validate_dataset(dataset: dict) -> list[str]:
    issues = []
    facts = dataset.get("facts", [])
    meta = dataset.get("metadata", {})

    if len(facts) != meta.get("total_facts", -1):
        issues.append(
            f"Fact count mismatch: metadata says {meta.get('total_facts')} but got {len(facts)}"
        )

    empty = [f["id"] for f in facts if not str(f.get("text", "")).strip()]
    if empty:
        issues.append(f"{len(empty)} fact(s) have empty text — IDs: {empty[:5]}")

    for i, fact in enumerate(facts):
        missing = _REQUIRED_FACT_KEYS - fact.keys()
        if missing:
            issues.append(f"Fact at index {i} is missing keys: {sorted(missing)}")
            break

    id_counts = {}
    for fact in facts:
        id_counts[fact["id"]] = id_counts.get(fact["id"], 0) + 1
    dupes = [id_ for id_, n in id_counts.items() if n > 1]
    if dupes:
        issues.append(f"{len(dupes)} duplicate fact ID(s): {dupes[:5]}")

    for lang in meta.get("languages", []):
        actual = sum(1 for f in facts if f["language_code"] == lang["code"])
        if actual != lang["fact_count"]:
            issues.append(
                f"Language {lang['code']}: expected {lang['fact_count']} facts, got {actual}"
            )

    return issues


def build_dataset(repo_path: Path) -> dict:
    loc_path = repo_path / LOCALIZATIONS_PATH

    if not loc_path.exists():
        raise FileNotFoundError(
            f"Localizations directory not found: {loc_path}\n"
            "Make sure --repo-path points to a valid meowfacts clone."
        )

    js_files = sorted(
        f for f in loc_path.iterdir()
        if f.is_file() and f.suffix == ".js" and f.name not in SKIP_FILES
    )

    if not js_files:
        raise RuntimeError(f"No localization JS files found in {loc_path}")

    languages = []
    facts = []

    for filepath in js_files:
        lang = parse_localization_file(filepath)
        if lang is None:
            continue

        languages.append(
            {k: lang[k] for k in ("code", "iso_code", "locale", "name", "local_name", "full_name", "fact_count")}
        )

        for idx, text in enumerate(lang["facts"], start=1):
            facts.append({
                "id": f"{lang['code']}-{idx:04d}",
                "language_code": lang["code"],
                "language_name": lang["name"],
                "language_iso": lang["iso_code"],
                "language_locale": lang["locale"],
                "language_full_name": lang["full_name"],
                "fact_index": idx,
                "text": text,
            })

    return {
        "metadata": {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source_repo": "https://github.com/wh-iterabb-it/meowfacts",
            "total_languages": len(languages),
            "total_facts": len(facts),
            "languages": languages,
        },
        "facts": facts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Dump all meowfacts to a dated JSON file.")
    parser.add_argument("--repo-path", type=Path, default=DEFAULT_REPO_PATH, metavar="PATH",
                        help=f"meowfacts repo clone (default: {DEFAULT_REPO_PATH})")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR, metavar="DIR",
                        help=f"where to write the JSON (default: {DEFAULT_OUTPUT_DIR})")
    args = parser.parse_args()

    repo_path = args.repo_path.resolve()
    output_dir = args.output_dir.resolve()

    print(f"Source: {repo_path}")

    try:
        dataset = build_dataset(repo_path)
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    for issue in validate_dataset(dataset):
        print(f"Warning: {issue}", file=sys.stderr)

    output_dir.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    output_path = output_dir / f"meowfacts_{date_str}.json"

    output_path.write_text(json.dumps(dataset, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Languages : {dataset['metadata']['total_languages']}")
    print(f"Facts     : {dataset['metadata']['total_facts']}")
    print(f"Output    : {output_path}")


if __name__ == "__main__":
    main()
