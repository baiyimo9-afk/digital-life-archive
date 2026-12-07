"""High-level diary packaging: daily ZIP, ima Markdown ZIP and Vault ZIP."""
from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

from exporters.html_exporter import HtmlExporter
from exporters.markdown_exporter import MarkdownExporter
from exporters.obsidian_exporter import ObsidianExporter


class ArchiveExporter:
    def __init__(self, settings: Any) -> None:
        self.settings = settings
        self.root = settings.archive_root
        self.export = settings.export_dir
        self.md = MarkdownExporter(settings)
        self.html = HtmlExporter(settings, self.md)
        self.obsidian = ObsidianExporter(settings)

    def package_day(self, md_path: Path) -> Path:
        date = self.md.diary_date(md_path)
        self.export.mkdir(parents=True, exist_ok=True)
        zip_path = self.export / f"{date}_日记.zip"
        embedded = self.html.export(md_path, "embedded")
        external = self.html.export(md_path, "external")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(md_path, f"My_Life_Archive/{md_path.relative_to(self.root)}")
            archive.write(embedded, f"My_Life_Archive/导出/{embedded.name}")
            archive.write(external, f"My_Life_Archive/导出/{external.name}")
            for media_file in self.md.media_references(md_path):
                archive.write(media_file, f"My_Life_Archive/{media_file.relative_to(self.root)}")
            external_dir = self.export / f"{date}_外链素材"
            if external_dir.exists():
                for file in external_dir.rglob("*"):
                    if file.is_file():
                        archive.write(file, f"My_Life_Archive/导出/{file.relative_to(self.export)}")
        return zip_path

    def package_ima_markdown(self, md_path: Path) -> Path:
        date = self.md.diary_date(md_path)
        folder = f"ima_导入专用_{date}"
        zip_path = self.export / f"{folder}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(md_path, f"{folder}/{md_path.relative_to(self.root)}")
            for media_file in self.md.media_references(md_path):
                archive.write(media_file, f"{folder}/{media_file.relative_to(self.root)}")
        return zip_path

    def build_all(self) -> list[Path]:
        self.root.mkdir(parents=True, exist_ok=True)
        self.md.rebuild_index()
        outputs: list[Path] = []
        for md_path in self.md.markdown_files():
            outputs.append(self.package_day(md_path))
            outputs.append(self.package_ima_markdown(md_path))
        outputs.append(self.obsidian.package_vault())
        self.md.rebuild_index()
        return outputs
