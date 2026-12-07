"""HTML export: compressed embedded edition and external-media edition."""
from __future__ import annotations

import base64
import html
import io
import re
import shutil
from pathlib import Path
from typing import Any

import markdown
from PIL import Image

IMAGE_TAG_RE = re.compile(r'<img\b[^>]*\bsrc="([^"]+)"[^>]*>')


class HtmlExporter:
    def __init__(self, settings: Any, markdown_exporter: Any) -> None:
        self.settings = settings
        self.md = markdown_exporter
        self.export = settings.export_dir

    @staticmethod
    def compressed_image(target: Path) -> tuple[bytes, str]:
        with Image.open(target) as image:
            image.load()
            if image.mode in ("RGBA", "LA", "P"):
                rgba = image.convert("RGBA")
                background = Image.new("RGB", rgba.size, "white")
                background.paste(rgba, mask=rgba.split()[-1])
                image = background
            elif image.mode != "RGB":
                image = image.convert("RGB")
            image.thumbnail((1080, 1080), Image.Resampling.LANCZOS)
            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=70, optimize=True)
            return buffer.getvalue(), "image/jpeg"

    def external_image_map(self, md_path: Path, date: str) -> dict[Path, str]:
        external_dir = self.export / f"{date}_外链素材"
        external_dir.mkdir(parents=True, exist_ok=True)
        mapping: dict[Path, str] = {}
        for media_file in self.md.media_references(md_path):
            relative = media_file.relative_to(self.md.root)
            destination = external_dir / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(media_file, destination)
            mapping[media_file] = f"{external_dir.name}/{relative.as_posix()}"
        return mapping

    def export(self, md_path: Path, mode: str) -> Path:
        text = md_path.read_text(encoding="utf-8")
        date = self.md.diary_date(md_path)
        title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), md_path.stem)
        body = markdown.markdown(text, extensions=["tables", "fenced_code"])

        if mode == "embedded":
            body = self._embed(md_path, body)
            out_path = self.export / f"{date}_内嵌版.html"
        elif mode == "external":
            body = self._external(md_path, body, date)
            out_path = self.export / f"{date}_外链版.html"
        else:
            raise ValueError(f"unknown HTML mode: {mode}")

        page = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
body {{ max-width: 860px; margin: 0 auto; padding: 24px 18px; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif; line-height: 1.75; color: #222; background: #fafafa; }}
img {{ max-width: 100%; border-radius: 12px; margin: 12px 0; box-shadow: 0 2px 12px rgba(0,0,0,.10); }}
table {{ border-collapse: collapse; width: 100%; font-size: 14px; }}
th, td {{ border: 1px solid #ddd; padding: 8px; }}
</style>
</head>
<body>
<p>{html.escape(date)}</p>
{body}
</body>
</html>"""
        self.export.mkdir(parents=True, exist_ok=True)
        out_path.write_text(page, encoding="utf-8")
        return out_path

    def _embed(self, md_path: Path, body: str) -> str:
        def replace_tag(match: re.Match[str]) -> str:
            src = match.group(1)
            target = (md_path.parent / src).resolve() if not src.startswith("/") else Path(src)
            if not target.exists():
                return match.group(0)
            data, mime = self.compressed_image(target)
            encoded = base64.b64encode(data).decode("ascii")
            return f'<img src="data:{mime};base64,{encoded}" alt="{html.escape(target.stem)}">'
        return IMAGE_TAG_RE.sub(replace_tag, body)

    def _external(self, md_path: Path, body: str, date: str) -> str:
        mapping = self.external_image_map(md_path, date)

        def replace_tag(match: re.Match[str]) -> str:
            src = match.group(1)
            target = (md_path.parent / src).resolve() if not src.startswith("/") else Path(src)
            if target not in mapping:
                return match.group(0)
            return f'<img src="{html.escape(mapping[target])}" alt="{html.escape(target.stem)}">'
        return IMAGE_TAG_RE.sub(replace_tag, body)
