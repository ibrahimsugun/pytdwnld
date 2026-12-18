"""Video kare-çıkarma (parçalama) için tahmin ve yardımcı mantık.

Gerçek çıkarma motoru (ffmpeg) sonra buraya takılacak. Şimdilik:
- süre okuma (ffprobe varsa gerçek, yoksa 0)
- kare sayısı + klasör boyutu tahmini (gerçek matematik)
- AI-dostu klasör/dosya isimlendirme şeması
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess

# Çıktı formatları — PNG kayıpsız, diğerleri AI için kompakt
FORMATS = {
    "PNG":  {"ext": "png",  "factor": 1.00, "ai": False},
    "JPG":  {"ext": "jpg",  "factor": 0.12, "ai": True},
    "WEBP": {"ext": "webp", "factor": 0.08, "ai": True},
}

# "En uzun kenar" piksel seçenekleri -> tipik PNG kare boyutu (KB)
SIZES = {
    "Orijinal": (1920, 1600),
    "1920 px":  (1920, 1600),
    "1280 px":  (1280, 720),
    "1024 px":  (1024, 460),
    "768 px":   (768, 260),
    "512 px":   (512, 120),
}


AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".opus", ".flac",
              ".3gp", ".amr", ".wma", ".aiff", ".alac"}


def is_audio(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in AUDIO_EXTS


def kind(path: str) -> str:
    return "audio" if is_audio(path) else "video"


def probe_duration(path: str) -> float:
    """Saniye cinsinden video süresi (ffprobe varsa). Yoksa 0.0."""
    if not shutil.which("ffprobe") or not os.path.isfile(path):
        return 0.0
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", path],
            capture_output=True, text=True, timeout=20)
        return float(out.stdout.strip() or 0)
    except Exception:
        return 0.0


def frame_count(duration_s: float, interval_s: float) -> int:
    if duration_s <= 0 or interval_s <= 0:
        return 0
    return int(duration_s // interval_s) + 1  # 0. saniyedeki kare dahil


def per_frame_kb(fmt: str, size_key: str) -> float:
    png_kb = SIZES.get(size_key, SIZES["1024 px"])[1]
    return png_kb * FORMATS.get(fmt, FORMATS["PNG"])["factor"]


def estimate(durations: list[float], interval_s: float, fmt: str, size_key: str):
    """(toplam_kare, tahmini_MB) döndürür."""
    frames = sum(frame_count(d, interval_s) for d in durations)
    mb = frames * per_frame_kb(fmt, size_key) / 1024.0
    return frames, mb


def mmss(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 60:02d}:{sec % 60:02d}"


def safe_slug(name: str) -> str:
    """Dosya/klasör için güvenli ad."""
    base = os.path.splitext(os.path.basename(name))[0]
    base = re.sub(r"[^\w\-. ]", "_", base, flags=re.UNICODE).strip()
    return base or "video"


def frame_name(index: int, t_sec: float, ext: str) -> str:
    """AI-dostu kare adı: frame_0001_t0m05s.png"""
    m, s = divmod(int(t_sec), 60)
    return f"frame_{index:04d}_t{m}m{s:02d}s.{ext}"


def output_folder(base_dir: str, video_name: str) -> str:
    """Her video için ayrı klasör: <base>/<slug>_frames"""
    return os.path.join(base_dir, f"{safe_slug(video_name)}_frames")
