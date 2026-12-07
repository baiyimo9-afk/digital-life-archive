#!/usr/bin/env python3
"""Incremental drive review entry point."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import load_settings
from src.pipeline import ReviewPipeline


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    settings = load_settings(args.config)
    pipeline = ReviewPipeline(settings)
    result = pipeline.run(dry_run=args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("auth_ok", True) else 2


if __name__ == "__main__":
    raise SystemExit(main())
