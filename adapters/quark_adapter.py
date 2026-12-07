"""Quark cloud drive adapter: listing, download, HLS playback streams and frames.

The adapter keeps network, ffmpeg and cookie details separate from diary
generation. Cookie values are never copied into logs or returned records.
"""
from __future__ import annotations

import http.cookiejar
import json
import re
import subprocess
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

import requests

TZ = timezone(timedelta(hours=8))
BASE = {"pr": "ucpro", "fr": "pc"}
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/146.0.0.0 Safari/537.36",
    "Referer": "https://pan.quark.cn/",
    "Accept": "application/json,*/*",
    "X-Requested-With": "XMLHttpRequest",
}


class QuarkAdapter:
    def __init__(self, settings: Any, session: requests.Session | None = None) -> None:
        self.settings = settings
        self.session = session or requests.Session()
        self.cookie_jar = Path(settings.quark.get("cookie_jar", "/path/to/quark/cookies.txt"))
        self._load_cookies()

    def _load_cookies(self) -> None:
        if self.cookie_jar.exists():
            self.session.cookies = http.cookiejar.MozillaCookieJar(str(self.cookie_jar))
            self.session.cookies.load(str(self.cookie_jar), ignore_discard=True, ignore_expires=True)

    @staticmethod
    def _is_ok(payload: dict[str, Any]) -> bool:
        return payload.get("code") in (0, "OK", 200) and payload.get("data") is not None

    def _request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        timeout = kwargs.pop("timeout", 20)
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = self.session.request(method, url, headers=HEADERS, timeout=timeout, **kwargs)
                if self.cookie_jar.exists():
                    self.session.cookies.save(str(self.cookie_jar), ignore_discard=True, ignore_expires=True)
                return response
            except requests.exceptions.RequestException as exc:
                last_error = exc
                if attempt == 2:
                    break
                time.sleep(2 * (attempt + 1))
        raise last_error  # type: ignore[misc]

    def check_auth(self) -> dict[str, Any]:
        result: dict[str, Any] = {"account": None, "member": None, "root_list": None}
        account = self._request("GET", "https://pan.quark.cn/account/info", params=BASE).json()
        member = self._request(
            "GET",
            "https://drive-pc.quark.cn/1/clouddrive/member",
            params=BASE | {"fetch_subscribe": "true", "_ch": "home"},
        ).json()
        root = self._request(
            "GET",
            "https://drive-pc.quark.cn/1/clouddrive/file/sort",
            params=BASE | {"pdir_fid": "0", "_page": 1, "_size": 1, "_fetch_total": 1},
        ).json()
        result["account"] = account.get("code")
        result["member"] = member.get("code")
        result["root_list"] = root.get("code")
        result["ok"] = result["account"] in (0, "OK", 200) and result["member"] == 0 and result["root_list"] == 0
        return result

    def list_directory(self, fid: str = "0") -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        page_size = int(self.settings.quark.get("page_size", 100))
        page = 1
        while True:
            params = BASE | {
                "pdir_fid": fid,
                "_page": page,
                "_size": page_size,
                "_fetch_total": 1,
                "_sort": "file_name:asc",
            }
            payload = self._request("GET", "https://drive-pc.quark.cn/1/clouddrive/file/sort", params=params).json()
            if not self._is_ok(payload):
                raise RuntimeError(f"listing failed: code={payload.get('code')}")
            batch = (payload.get("data") or {}).get("list", [])
            items.extend(batch)
            if len(batch) < page_size:
                break
            page += 1
            if page > 20:
                break
        return items

    def collect_files(self) -> list[dict[str, Any]]:
        files: list[dict[str, Any]] = []
        seen_dirs: set[str] = set()
        queue: list[tuple[str, int]] = [("0", 0)]
        while queue:
            fid, depth = queue.pop(0)
            if fid in seen_dirs or depth > 5:
                continue
            seen_dirs.add(fid)
            for item in self.list_directory(fid):
                if item.get("dir"):
                    if depth < 5:
                        queue.append((str(item["fid"]), depth + 1))
                else:
                    files.append(item)
        return files

    def fetch_play_entry(self, fid: str, resolution: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
        play = self._request(
            "GET",
            "https://drive-pc.quark.cn/1/clouddrive/file/play",
            params=BASE | {"fid": fid, "resolution": resolution},
        ).json()
        entries = (play.get("data") or {}).get("video_list", [])
        return play, entries[0] if entries else None

    @staticmethod
    def hls_segment_urls(session: requests.Session, url: str, depth: int = 0) -> list[str]:
        response = session.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        segments: list[str] = []
        for line in response.text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            resolved = urllib.parse.urljoin(url, line)
            if line.lower().endswith(".m3u8") and depth < 1:
                segments.extend(QuarkAdapter.hls_segment_urls(session, resolved, depth + 1))
            else:
                segments.append(resolved)
        return segments

    def download_hls(self, playlist_url: str, destination: Path) -> dict[str, Any]:
        segment_dir = destination.parent / "hls_segments"
        segment_dir.mkdir(parents=True, exist_ok=True)
        segment_paths: list[Path] = []
        segments = self.hls_segment_urls(self.session, playlist_url)
        started = time.perf_counter()
        try:
            for index, segment_url in enumerate(segments):
                response = self.session.get(segment_url, headers=HEADERS, timeout=30)
                response.raise_for_status()
                segment_path = segment_dir / f"seg_{index:04d}.ts"
                segment_path.write_bytes(response.content)
                segment_paths.append(segment_path)
            network_sec = time.perf_counter() - started
            concat_file = segment_dir / "concat.txt"
            concat_file.write_text("".join(f"file '{p}'\n" for p in segment_paths), encoding="utf-8")
            merge = subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(destination)],
                capture_output=True,
                text=True,
                timeout=180,
            )
            if merge.returncode != 0:
                merge = subprocess.run(
                    ["ffmpeg", "-y", "-hide_banner", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_file), str(destination)],
                    capture_output=True,
                    text=True,
                    timeout=180,
                )
            if merge.returncode != 0 or not destination.exists():
                raise RuntimeError("hls_merge_failed")
            segment_bytes = sum(p.stat().st_size for p in segment_paths)
            return {
                "local_size": destination.stat().st_size,
                "segment_count": len(segments),
                "segment_bytes": segment_bytes,
                "network_sec": round(network_sec, 3),
            }
        finally:
            import shutil

            shutil.rmtree(segment_dir, ignore_errors=True)

    def download_direct(self, url: str, destination: Path) -> int:
        with self.session.get(url, headers=HEADERS, stream=True, timeout=30) as response:
            if response.status_code not in (200, 206):
                raise RuntimeError(f"stream_status={response.status_code}")
            with destination.open("wb") as handle:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        handle.write(chunk)
        return destination.stat().st_size

    @staticmethod
    def probe_media(path: Path) -> dict[str, Any]:
        probe = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(path)],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if probe.returncode != 0:
            raise RuntimeError("ffprobe_failed")
        payload = json.loads(probe.stdout)
        video = next((stream for stream in payload.get("streams", []) if stream.get("codec_type") == "video"), {})
        return {
            "duration_sec": round(float(payload.get("format", {}).get("duration", 0) or video.get("duration", 0) or 0), 3),
            "resolution": f"{video.get('width', '?')}x{video.get('height', '?')}",
            "codec": video.get("codec_name", "unknown"),
            "fps": video.get("r_frame_rate", "unknown"),
        }

    def frame_interval(self, duration_sec: float) -> tuple[int, str]:
        review = self.settings.review
        small = int(review.get("small_video_frame_interval_sec", 5))
        large = int(review.get("large_video_frame_interval_sec", 10))
        one_hour = int(review.get("one_hour_video_frame_interval_sec", 30))
        two_hour = int(review.get("two_hour_video_frame_interval_sec", 60))
        if duration_sec >= 7200:
            return two_hour, "two_hour_plus"
        if duration_sec >= 3600:
            return one_hour, "one_hour_plus"
        if duration_sec < 300:
            return small, "short_video"
        return large, "large_video"

    def extract_frames(self, video_path: Path, frame_dir: Path, interval_sec: int) -> list[Path]:
        frame_dir.mkdir(parents=True, exist_ok=True)
        extract = subprocess.run(
            ["ffmpeg", "-hide_banner", "-v", "error", "-i", str(video_path), "-vf", f"fps=1/{interval_sec}", "-q:v", "3", str(frame_dir / "frame_%04d.jpg")],
            capture_output=True,
            text=True,
            timeout=300,
        )
        frames = sorted(frame_dir.glob("frame_*.jpg"))
        if extract.returncode != 0 or not frames:
            fallback = frame_dir / "fallback.jpg"
            subprocess.run(
                ["ffmpeg", "-hide_banner", "-v", "error", "-i", str(video_path), "-frames:v", "1", str(fallback)],
                capture_output=True,
                text=True,
                timeout=120,
            )
            frames = [fallback] if fallback.exists() else []
        return frames

    @staticmethod
    def event_time(item: dict[str, Any]) -> tuple[str | None, str | None]:
        for key in ("created_at", "create_time", "updated_at", "update_time", "modify_time"):
            value = item.get(key)
            if value in (None, "", 0):
                continue
            try:
                numeric = float(value)
                seconds = numeric / 1000 if numeric > 10**12 else numeric
                return datetime.fromtimestamp(seconds, TZ).isoformat(timespec="seconds"), key
            except (TypeError, ValueError, OSError):
                continue
        name = str(item.get("name") or "")
        match = re.search(r"(20\d{2})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})", name)
        if match:
            dt = datetime(*(int(x) for x in match.groups()), tzinfo=TZ)
            return dt.isoformat(timespec="seconds"), "filename_timestamp"
        return None, None

    @staticmethod
    def iter_candidates(files: list[dict[str, Any]]) -> Iterator[dict[str, Any]]:
        for item in files:
            yield item
