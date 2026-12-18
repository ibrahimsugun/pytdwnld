"""Arayüz ile indirme motoru arasındaki ortak veri modelleri."""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from enum import Enum


class Step(str, Enum):
    VIDEO = "video"
    AUDIO = "audio"
    SUBS = "subs"
    TRANSCRIBE = "transcribe"

    @property
    def label(self) -> str:
        return {
            Step.VIDEO: "Video",
            Step.AUDIO: "Ses",
            Step.SUBS: "Altyazı",
            Step.TRANSCRIBE: "Transkript",
        }[self]


class Status(str, Enum):
    QUEUED = "queued"
    FETCHING = "fetching"
    RUNNING = "running"
    PAUSED = "paused"
    DONE = "done"
    ERROR = "error"
    CANCELLED = "cancelled"

    @property
    def label(self) -> str:
        return {
            Status.QUEUED: "Sırada",
            Status.FETCHING: "Bilgi alınıyor",
            Status.RUNNING: "İndiriliyor",
            Status.PAUSED: "Duraklatıldı",
            Status.DONE: "Tamamlandı",
            Status.ERROR: "Hata",
            Status.CANCELLED: "İptal edildi",
        }[self]


@dataclass
class DownloadOptions:
    video: bool = True
    video_quality: str = "En iyi"
    video_format: str = "mp4"

    audio: bool = True
    audio_format: str = "mp3"
    audio_bitrate: str = "192 kbps"

    subs: bool = False
    subs_lang: str = "Türkçe"
    subs_format: str = "srt"

    transcribe: bool = False
    whisper_model: str = "small"
    transcribe_lang: str = "Otomatik"

    output_dir: str = ""
    concurrency: int = 2

    def steps(self) -> list[Step]:
        out = []
        if self.video:
            out.append(Step.VIDEO)
        if self.audio:
            out.append(Step.AUDIO)
        if self.subs:
            out.append(Step.SUBS)
        if self.transcribe:
            out.append(Step.TRANSCRIBE)
        return out

    def extensions(self) -> list[str]:
        """Bir video klasöründe oluşacak dosya uzantıları (sırayla)."""
        exts = []
        if self.video:
            exts.append(self.video_format)
        if self.audio:
            exts.append(self.audio_format)
        if self.subs:
            exts.append(self.subs_format)
        if self.transcribe:
            exts.append("txt")
        return exts


@dataclass
class VideoInfo:
    url: str
    title: str = ""
    uploader: str = ""
    duration: int = 0  # saniye
    views: int = 0
    upload_date: str = ""


_ids = itertools.count(1)


@dataclass
class Task:
    url: str
    steps: list[Step]
    id: int = field(default_factory=lambda: next(_ids))
    info: VideoInfo | None = None
    folder: str = ""
    status: Status = Status.QUEUED
    current_step: Step | None = None
    step_state: dict = field(default_factory=dict)  # Step -> "wait" | "run" | "done" | "error"
    progress: float = 0.0  # 0..1, tüm adımlar dahil
    speed: str = ""
    eta: str = ""
    error: str = ""

    def __post_init__(self):
        if not self.step_state:
            self.step_state = {s: "wait" for s in self.steps}
