#!/usr/bin/env python3
"""Upload one diary day's Markdown and evidence images to an ima knowledge base."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.ima_adapter import ImaAdapter
from src.config import load_settings


def find_diary(settings: Any, day: str) -> Path:
    year = day[:4]
    month = int(day[5:7])
    candidate = settings.timeline_dir / f"{year}年" / f"{month}月" / f"{day}.md"
    if not candidate.exists():
        raise FileNotFoundError(candidate)
    return candidate


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("day", nargs="?", help="Diary date YYYY-MM-DD; defaults to today")
    args = parser.parse_args()
    settings = load_settings(args.config)
    day = args.day or date.today().isoformat()
    knowledge_base_id = settings.ima.get("knowledge_base_id", "")
    if not knowledge_base_id:
        raise RuntimeError("ima.knowledge_base_id is not configured")

    source_md = find_diary(settings, day)
    staging_dir = settings.export_dir / "ima_api_stage" / day
    adapter = ImaAdapter(settings)
    entries = adapter.upload_diary_day(day, source_md, staging_dir, knowledge_base_id)
    manifest_path = settings.export_dir / f"ima_api_manifest_{day}.json"
    manifest_path.write_text(
        json.dumps({"day": day, "entries": entries}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({"ok": True, "day": day, "uploaded": len(entries), "manifest": str(manifest_path)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
