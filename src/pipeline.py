"""Review pipeline: classify drive files, download streams, decode videos and keep evidence frames."""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from adapters.quark_adapter import QuarkAdapter


class ReviewPipeline:
    def __init__(self, settings: Any, adapter: QuarkAdapter | None = None) -> None:
        self.settings = settings
        self.adapter = adapter or QuarkAdapter(settings)
        self.media_dir = settings.media_dir
        self.temp_dir = Path(settings.quark.get("temp_dir", "/path/to/temp/review"))

    def classify(self, files: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        large_limit = int(self.settings.quark.get("large_file_limit_mib", 50)) * 1024 * 1024
        photos: list[dict[str, Any]] = []
        small_videos: list[dict[str, Any]] = []
        large_videos: list[dict[str, Any]] = []
        for item in files:
            size = int(item.get("size", 0) or 0)
            format_type = str(item.get("format_type", ""))
            if format_type.startswith("image"):
                photos.append(item)
            elif format_type.startswith("video"):
                if size > large_limit:
                    large_videos.append(item)
                else:
                    small_videos.append(item)
        return {"photos": photos, "small_videos": small_videos, "large_videos": large_videos}

    def evidence_dir(self, event_time: str | None) -> Path:
        date_key = (event_time or "")[:10] or "unknown-date"
        return self.media_dir / date_key

    def save_photo_evidence(self, source: Path, fid: str, event_time: str | None) -> str | None:
        out_dir = self.evidence_dir(event_time)
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"{fid}.jpg"
        proc = subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-v", "error", "-i", str(source), "-vf", "scale=800:-2", "-q:v", "4", str(out)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode == 0 and out.exists():
            return out.relative_to(self.settings.archive_root).as_posix()
        return None

    def save_video_evidence(self, frame: Path, fid: str, event_time: str | None) -> str | None:
        out_dir = self.evidence_dir(event_time)
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / f"{fid}.jpg"
        try:
            shutil.copy2(frame, out)
            return out.relative_to(self.settings.archive_root).as_posix()
        except OSError:
            return None

    def process_video(self, item: dict[str, Any], work_dir: Path) -> dict[str, Any]:
        fid = str(item["fid"])
        play, entry = self.adapter.fetch_play_entry(fid, "raw")
        quality = "raw"
        fallback_reason: str | None = None
        if entry is None:
            play, entry = self.adapter.fetch_play_entry(fid, "low")
            quality = "low"
            fallback_reason = "raw_play_unavailable"
        if entry is None:
            raise RuntimeError("no_play_entry")

        video_path = work_dir / "source.mp4"
        entry_url = entry.get("url", "")
        use_hls = entry.get("format") == "m3u8" or ".m3u8" in entry_url.lower()
        started = time.perf_counter()
        if use_hls:
            hls_info = self.adapter.download_hls(entry_url, video_path)
            local_size = hls_info.pop("local_size")
            download_sec = hls_info.pop("network_sec")
            stream_info: dict[str, Any] = dict(hls_info)
        else:
            local_size = self.adapter.download_direct(entry_url, video_path)
            download_sec = time.perf_counter() - started
            stream_info = {"stream_quality": quality, "stream_format": entry.get("format")}

        meta = self.adapter.probe_media(video_path)
        decode = subprocess.run(
            ["ffmpeg", "-hide_banner", "-v", "error", "-i", str(video_path), "-f", "null", "-"],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if decode.returncode != 0:
            raise RuntimeError("full_decode_failed")

        interval, interval_reason = self.adapter.frame_interval(float(meta.get("duration_sec", 0)))
        frame_dir = work_dir / "frames"
        frames = self.adapter.extract_frames(video_path, frame_dir, interval)
        event_time, event_source = self.adapter.event_time(item)
        evidence = self.save_video_evidence(frames[len(frames) // 2], fid, event_time) if frames else None
        return {
            "fid": fid,
            "kind": "video",
            "local_size_bytes": local_size,
            "download_sec": round(download_sec, 3),
            "frame_count": len(frames),
            "frame_interval_sec": interval,
            "frame_interval_reason": interval_reason,
            "event_time": event_time,
            "event_time_source": event_source,
            "evidence_path": evidence,
            "stream_quality": quality,
            "fallback_reason": fallback_reason,
            "media": meta,
        }

    def process_photo(self, item: dict[str, Any], work_dir: Path) -> dict[str, Any]:
        fid = str(item["fid"])
        url = None
        download = self.adapter._request(
            "POST",
            "https://drive-pc.quark.cn/1/clouddrive/file/download",
            json={"fids": [fid]},
        ).json()
        entries = (download.get("data") or {}).get("list", [])
        if entries:
            url = entries[0].get("download_url")
        for preview_field in ("preview_url", "big_thumbnail", "thumbnail"):
            if not url and item.get(preview_field):
                url = item[preview_field]
        if not url:
            raise RuntimeError("no_image_url")

        started = time.perf_counter()
        with self.adapter.session.get(url, headers=QuarkAdapter.HEADERS, stream=True, timeout=30) as response:
            if response.status_code not in (200, 206):
                raise RuntimeError(f"image_stream_status={response.status_code}")
            content_type = response.headers.get("content-type", "")
            ext = ".webp" if "webp" in content_type else ".png" if "png" in content_type else ".jpg"
            image_path = work_dir / f"source{ext}"
            with image_path.open("wb") as handle:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        handle.write(chunk)
        meta = self.adapter.probe_media(image_path)
        event_time, event_source = self.adapter.event_time(item)
        evidence = self.save_photo_evidence(image_path, fid, event_time)
        return {
            "fid": fid,
            "kind": "photo",
            "local_size_bytes": image_path.stat().st_size,
            "download_sec": round(time.perf_counter() - started, 3),
            "event_time": event_time,
            "event_time_source": event_source,
            "evidence_path": evidence,
            "media": meta,
        }

    def run(self, dry_run: bool = False) -> dict[str, Any]:
        auth = self.adapter.check_auth()
        if not auth.get("ok"):
            return {"auth_ok": False, "auth": auth}
        files = self.adapter.collect_files()
        groups = self.classify(files)
        records: list[dict[str, Any]] = []
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        for kind, group in groups.items():
            for item in group:
                work_dir = self.temp_dir / f"item_{item.get('fid')}"
                work_dir.mkdir(parents=True, exist_ok=True)
                try:
                    if kind == "photos":
                        records.append(self.process_photo(item, work_dir))
                    else:
                        records.append(self.process_video(item, work_dir))
                except Exception as exc:
                    records.append({"fid": str(item.get("fid")), "kind": kind, "error": type(exc).__name__, "detail": str(exc)})
                finally:
                    shutil.rmtree(work_dir, ignore_errors=True)
        return {"auth_ok": True, "candidate_files": len(files), "groups": groups, "records": records, "dry_run": dry_run}
