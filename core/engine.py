"""Sahte (simülasyon) indirme motoru.

Arayüzün canlı görünmesi için var. İlerlemeyi, hızı ve adım durumlarını
taklit eder. Gerçek yt-dlp motoru sonra aynı arayüzle (submit / callback)
bunun yerine takılacak.
"""
from __future__ import annotations

import random
import threading
import time
from typing import Callable

from .models import Status, Step, Task, VideoInfo


def _fmt_eta(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 60:02d}:{sec % 60:02d}"


class FakeEngine:
    def __init__(self, on_update: Callable[[Task], None]):
        self._on_update = on_update
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []

    def submit(self, task: Task) -> None:
        t = threading.Thread(target=self._run, args=(task,), daemon=True)
        self._threads.append(t)
        t.start()

    def shutdown(self) -> None:
        self._stop.set()

    # --- iç mantık ---------------------------------------------------
    def _run(self, task: Task) -> None:
        # 1) video bilgisini "çek"
        task.status = Status.FETCHING
        self._on_update(task)
        time.sleep(random.uniform(0.6, 1.4))
        if self._stop.is_set():
            return
        task.info = VideoInfo(
            url=task.url,
            title=task.info.title if task.info else _fake_title(task.url),
            uploader=random.choice(["Kanal A", "Müzik TV", "Belgesel", "Eğitim+"]),
            duration=random.randint(90, 3600),
            views=random.randint(1_000, 9_000_000),
            upload_date="20251104",
        )

        # 2) adımları sırayla "indir"
        task.status = Status.RUNNING
        n = max(1, len(task.steps))
        for i, step in enumerate(task.steps):
            if self._stop.is_set():
                return
            task.current_step = step
            task.step_state[step] = "run"
            pct = 0.0
            while pct < 1.0:
                if self._stop.is_set():
                    return
                pct = min(1.0, pct + random.uniform(0.02, 0.08))
                task.progress = (i + pct) / n
                task.speed = f"{random.uniform(1.5, 12.0):.1f} MB/s"
                task.eta = _fmt_eta((1 - pct) * random.uniform(5, 30))
                self._on_update(task)
                time.sleep(0.07)
            task.step_state[step] = "done"
            self._on_update(task)

        task.current_step = None
        task.speed = ""
        task.eta = ""
        task.progress = 1.0
        task.status = Status.DONE
        self._on_update(task)


def _fake_title(url: str) -> str:
    base = [
        "Harika Bir Video",
        "Python ile Otomasyon",
        "Lo-fi Çalışma Müziği",
        "Doğa Belgeseli 4K",
        "Nasıl Yapılır Rehberi",
    ]
    return random.choice(base)
