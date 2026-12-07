"""Tencent ima knowledge-base adapter.

This module talks only to the official ima API and COS endpoints. Long-lived
credentials are read from settings/environment; COS temporary credentials are
used once and are never written into logs or manifests.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import mimetypes
import time
from pathlib import Path
from typing import Any

import requests

MARKDOWN_MEDIA_TYPE = 7
IMAGE_MEDIA_TYPE = 9
DOCUMENT_LIMIT_BYTES = 10 * 1024 * 1024
IMAGE_LIMIT_BYTES = 30 * 1024 * 1024


class ImaAdapter:
    def __init__(self, settings: Any, session: requests.Session | None = None) -> None:
        self.settings = settings
        self.client_id, self.api_key = settings.ima_credentials()
        self.base_url = settings.ima.get("api_base_url", "https://ima.qq.com").rstrip("/")
        self.session = session or requests.Session()
        if not self.client_id or not self.api_key:
            raise RuntimeError("missing ima client id or api key")

    def _post(self, api_path: str, body: dict[str, Any]) -> dict[str, Any]:
        response = self.session.post(
            f"{self.base_url}/{api_path}",
            headers={
                "ima-openapi-clientid": self.client_id,
                "ima-openapi-apikey": self.api_key,
                "Content-Type": "application/json",
            },
            json=body,
            timeout=30,
        )
        payload = response.json()
        if payload.get("code") != 0:
            raise RuntimeError(f"ima API {api_path} failed: {payload.get('msg') or payload}")
        return payload.get("data") or {}

    def check_repeated(self, knowledge_base_id: str, entries: list[dict[str, Any]]) -> set[str]:
        if not entries:
            return set()
        data = self._post(
            "openapi/wiki/v1/check_repeated_names",
            {"knowledge_base_id": knowledge_base_id, "params": entries},
        )
        results = data.get("results") or []
        return {item.get("name") for item in results if item.get("is_repeated")}

    @staticmethod
    def inspect_file(file_path: Path) -> dict[str, Any]:
        ext = file_path.suffix.lower()
        size = file_path.stat().st_size
        content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
        if ext in (".md", ".markdown", ".txt"):
            media_type = MARKDOWN_MEDIA_TYPE
            limit = DOCUMENT_LIMIT_BYTES
        elif ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
            media_type = IMAGE_MEDIA_TYPE
            limit = IMAGE_LIMIT_BYTES
        else:
            raise RuntimeError(f"unsupported ima file type: {ext}")
        if size > limit:
            raise RuntimeError(f"file exceeds ima limit: {file_path.name} ({size} bytes)")
        return {"file_name": file_path.name, "file_size": size, "content_type": content_type, "file_ext": ext.lstrip("."), "media_type": media_type}

    @staticmethod
    def _cos_authorization(secret_id: str, secret_key: str, method: str, pathname: str, host: str, content_length: int, start_time: str, expired_time: str) -> str:
        key_time = f"{start_time};{expired_time}"
        sign_key = hmac.new(secret_key.encode(), key_time.encode(), hashlib.sha1).hexdigest()
        headers = {"content-length": str(content_length), "host": host}
        header_keys = sorted(headers)
        http_headers = "&".join(f"{key}={headers[key]}" for key in header_keys)
        http_string = f"{method.lower()}\n{pathname}\n\n{http_headers}\n"
        string_to_sign = f"sha1\n{key_time}\n{hashlib.sha1(http_string.encode()).hexdigest()}\n"
        signature = hmac.new(sign_key.encode(), string_to_sign.encode(), hashlib.sha1).hexdigest()
        return "&".join(
            [
                "q-sign-algorithm=sha1",
                f"q-ak={secret_id}",
                f"q-sign-time={key_time}",
                f"q-key-time={key_time}",
                f"q-header-list={';'.join(header_keys)}",
                "q-url-param-list=",
                f"q-signature={signature}",
            ]
        )

    def _cos_upload(self, file_path: Path, credential: dict[str, Any], content_type: str) -> None:
        bucket = credential["bucket_name"]
        region = credential["region"]
        host = f"{bucket}.cos.{region}.myqcloud.com"
        pathname = f"/{credential['cos_key']}"
        file_bytes = file_path.read_bytes()
        start_time = str(credential.get("start_time") or int(time.time()))
        expired_time = str(credential.get("expired_time") or int(time.time()) + 3600)
        authorization = self._cos_authorization(
            credential["secret_id"], credential["secret_key"], "PUT", pathname, host, len(file_bytes), start_time, expired_time
        )
        response = self.session.put(
            f"https://{host}{pathname}",
            data=file_bytes,
            headers={
                "Content-Type": content_type,
                "Content-Length": str(len(file_bytes)),
                "Authorization": authorization,
                "x-cos-security-token": credential["token"],
            },
            timeout=300,
        )
        if not (200 <= response.status_code < 300):
            raise RuntimeError(f"COS upload failed: HTTP {response.status_code} {response.text[:200]}")

    def upload_file(self, file_path: Path, knowledge_base_id: str, title: str | None = None) -> dict[str, Any]:
        meta = self.inspect_file(file_path)
        title = title or meta["file_name"]
        repeated = self.check_repeated(knowledge_base_id, [{"name": title, "media_type": meta["media_type"]}])
        if title in repeated:
            return {"title": title, "media_type": meta["media_type"], "skipped": True}

        created = self._post(
            "openapi/wiki/v1/create_media",
            {
                "file_name": title,
                "file_size": meta["file_size"],
                "content_type": meta["content_type"],
                "knowledge_base_id": knowledge_base_id,
                "file_ext": meta["file_ext"],
            },
        )
        media_id = created.get("media_id")
        credential = created.get("cos_credential") or {}
        if not media_id or not credential:
            raise RuntimeError("create_media did not return media_id or COS credential")

        self._cos_upload(file_path, credential, meta["content_type"])

        added = self._post(
            "openapi/wiki/v1/add_knowledge",
            {
                "media_type": meta["media_type"],
                "media_id": media_id,
                "title": title,
                "knowledge_base_id": knowledge_base_id,
                "file_info": {"cos_key": credential["cos_key"], "file_size": meta["file_size"], "file_name": title},
            },
        )
        added_media_id = added.get("media_id") or media_id
        media_info: dict[str, Any] = {}
        try:
            info = self._post("openapi/wiki/v1/get_media_info", {"media_id": added_media_id})
            url_info = info.get("url_info") or {}
            media_info = {"media_type": info.get("media_type"), "url": url_info.get("url", "")}
        except Exception:
            media_info = {"media_type": meta["media_type"], "url": ""}
        return {"title": title, "source_file": file_path.name, "media_type": meta["media_type"], "media_id": added_media_id, "file_size": meta["file_size"], "content_type": meta["content_type"], "media_info": media_info}

    def upload_diary_day(self, day: str, source_md: Path, staging_dir: Path, knowledge_base_id: str) -> list[dict[str, Any]]:
        import re
        import shutil

        staging_dir.mkdir(parents=True, exist_ok=True)
        image_entries: list[dict[str, Any]] = []
        url_map: dict[str, str] = {}
        seen: set[Path] = set()

        text = source_md.read_text(encoding="utf-8")
        for alt, href in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", text):
            source_image = (source_md.parent / href).resolve()
            if not source_image.exists() or source_image in seen:
                continue
            seen.add(source_image)
            staged_path = staging_dir / f"{day}_{source_image.name}"
            shutil.copy2(source_image, staged_path)
            entry = self.upload_file(staged_path, knowledge_base_id, staged_path.name)
            image_entries.append(entry)
            url_map[entry["source_file"]] = entry.get("media_info", {}).get("url", "")

        staged_md = staging_dir / f"{day}_日记.md"
        staged_text = source_md.read_text(encoding="utf-8")
        for alt, href in re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", staged_text):
            source_image = (source_md.parent / href).resolve()
            staged_name = f"{day}_{source_image.name}"
            target = url_map.get(staged_name) or staged_name
            staged_text = staged_text.replace(f"![{alt}]({href})", f"![{alt}]({target})")
        staged_md.write_text(staged_text, encoding="utf-8")
        md_entry = self.upload_file(staged_md, knowledge_base_id, staged_md.name)
        return image_entries + [md_entry]
