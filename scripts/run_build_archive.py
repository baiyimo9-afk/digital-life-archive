#!/usr/bin/env python3
"""Build Markdown index, HTML packages, daily ZIP and Obsidian Vault ZIP."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from exporters.archive_exporter import ArchiveExporter
from src.config import load_settings


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    args = parser.parse_args()
    settings = load_settings(args.config)
    exporter = ArchiveExporter(settings)
    outputs = exporter.build_all()
    print(json.dumps({"ok": True, "outputs": [str(path) for path in outputs]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
