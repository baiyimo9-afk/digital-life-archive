"""Obsidian Vault configuration and ZIP packaging."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any


class ObsidianExporter:
    def __init__(self, settings: Any) -> None:
        self.settings = settings
        self.root = settings.archive_root
        self.export = settings.export_dir
        self.obsidian_dir = self.root / ".obsidian"

    def ensure_config(self) -> None:
        self.obsidian_dir.mkdir(parents=True, exist_ok=True)
        configs = {
            "app.json": {
                "attachmentFolderPath": "03_媒体素材",
                "newFileLocation": "folder",
                "newFileFolderPath": "01_时间线",
                "showFrontmatter": True,
                "useMarkdownLinks": True,
            },
            "appearance.json": {"theme": "obsidian"},
            "core-plugins.json": [
                "file-explorer", "search", "graph", "backlink", "tag-pane",
                "properties", "note-composer", "command-palette", "outline",
                "word-count", "switcher", "bookmarks", "canvas",
            ],
        }
        for name, data in configs.items():
            (self.obsidian_dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def package_vault(self) -> Path:
        self.ensure_config()
        vault_zip = self.export / "My_Life_Archive_Obsidian.zip"
        self.export.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(vault_zip, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in self.root.rglob("*"):
                if not path.is_file() or path == vault_zip or self.export in path.parents:
                    continue
                archive.write(path, f"My_Life_Archive/{path.relative_to(self.root)}")
        return vault_zip
