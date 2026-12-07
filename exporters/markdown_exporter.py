"""Markdown diary index and evidence-reference helpers."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

IMAGE_REF_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.S)


class MarkdownExporter:
    def __init__(self, settings: Any) -> None:
        self.settings = settings
        self.root = settings.archive_root
        self.timeline = settings.timeline_dir
        self.media = settings.media_dir
        self.export = settings.export_dir

    @staticmethod
    def parse_frontmatter(text: str) -> dict[str, str]:
        match = FRONTMATTER_RE.match(text)
        data: dict[str, str] = {}
        if not match:
            return data
        for line in match.group(1).splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                data[key.strip()] = value.strip().strip("\"'")
        return data

    def markdown_files(self) -> list[Path]:
        return sorted(self.timeline.rglob("*.md"), reverse=True)

    def media_references(self, md_path: Path) -> list[Path]:
        text = md_path.read_text(encoding="utf-8")
        files: list[Path] = []
        for _, src in IMAGE_REF_RE.findall(text):
            candidate = (md_path.parent / src).resolve() if not src.startswith("/") else Path(src)
            if candidate.exists() and candidate.is_file():
                files.append(candidate)
        return files

    def rebuild_index(self) -> Path:
        rows: list[tuple[str, str, Path, dict[str, str]]] = []
        for md_path in self.markdown_files():
            text = md_path.read_text(encoding="utf-8")
            meta = self.parse_frontmatter(text)
            title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), md_path.stem)
            date = meta.get("date") or md_path.stem
            rows.append((date, title, md_path, meta))

        lines = ["# Digital Life Archive · Index", "", "Daily diaries keep timeline, visible evidence and activity clues.", ""]
        for date, title, md_path, _meta in sorted(rows, reverse=True):
            lines.append(f"- **{date}** · [{title}]({md_path.relative_to(self.root).as_posix()})")
        index_path = self.root / "00_总索引.md"
        index_path.write_text("\n".join(lines), encoding="utf-8")
        return index_path

    @staticmethod
    def guard_report_without_embedded_images(text: str) -> None:
        if "data:image/" in text:
            raise ValueError("Reports must not embed Base64/data-URI images; use relative external paths or plain text.")

    @staticmethod
    def diary_date(md_path: Path) -> str:
        text = md_path.read_text(encoding="utf-8")
        meta = MarkdownExporter.parse_frontmatter(text)
        return meta.get("date") or md_path.stem

    @staticmethod
    def safe_name(value: str) -> str:
        return re.sub(r"[\\/:*?\"<>|]", "_", value).strip() or "unnamed"
