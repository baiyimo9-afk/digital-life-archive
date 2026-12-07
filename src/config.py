"""Configuration loading for the digital life archive."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml


class Settings:
    def __init__(self, raw: dict[str, Any], base_dir: Path) -> None:
        self.raw = raw
        self.base_dir = base_dir
        self.quark = raw.get("quark", {})
        self.archive = raw.get("archive", {})
        self.review = raw.get("review", {})
        self.exporters = raw.get("exporters", {})
        self.ima = raw.get("ima", {})
        self.security = raw.get("security", {})

    def path(self, section: str, key: str, default: str) -> Path:
        value = self.raw.get(section, {}).get(key, default)
        return Path(os.path.expandvars(str(value))).expanduser()

    @property
    def archive_root(self) -> Path:
        return self.path("archive", "root", str(self.base_dir / "digital-life-archive"))

    @property
    def timeline_dir(self) -> Path:
        return self.archive_root / self.archive.get("timeline_dir", "01_时间线")

    @property
    def media_dir(self) -> Path:
        return self.archive_root / self.archive.get("media_dir", "03_媒体素材")

    @property
    def reports_dir(self) -> Path:
        return self.archive_root / self.archive.get("reports_dir", "04_汇总报告")

    @property
    def export_dir(self) -> Path:
        return self.archive_root / self.archive.get("export_dir", "导出")

    def ima_credentials(self) -> tuple[str, str]:
        client_id = os.environ.get(self.ima.get("client_id_env", "IMA_CLIENT_ID"), "")
        api_key = os.environ.get(self.ima.get("api_key_env", "IMA_API_KEY"), "")
        credentials_file = self.ima.get("credentials_file")
        if credentials_file and Path(credentials_file).exists() and not (client_id and api_key):
            creds = yaml.safe_load(Path(credentials_file).read_text(encoding="utf-8")) or {}
            client_id = client_id or str(creds.get("client_id", ""))
            api_key = api_key or str(creds.get("api_key", ""))
        return client_id, api_key


def load_settings(config_path: str | Path) -> Settings:
    path = Path(config_path).expanduser().resolve()
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return Settings(raw, path.parent)
