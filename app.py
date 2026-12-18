"""Media Downloader - modern arayüz (v2).

Şimdilik yalnızca arayüz: indirme/işleme motorları simülasyondur
(core/engine.py). Gerçek yt-dlp / ffmpeg / Whisper motorları sonra
aynı arayüzle takılacak.

Görünümler:
  • İndirici        — YouTube/Instagram/TikTok'tan video/ses/altyazı/transkript
  • Video Parçalama — videoyu belirli aralıklarla kare görsellere böler
  • Altyazı Ayıkla  — video/ses dosyalarından altyazı çıkarır veya üretir

Çalıştırma:  python app.py
"""
from __future__ import annotations

import os
import queue

import customtkinter as ctk

from core.assets import placeholder_thumb
from core.engine import FakeEngine
from core.models import DownloadOptions, Status, Step, Task
from core.tooltip import add_tip

APP_NAME = "Media Downloader"
VERSION = "2.0"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# Palet — yumuşak, SaaS tonları
BG = "#0e1014"            # pencere arka planı
CARD = "#161922"         # panel / kart
CARD2 = "#1d212b"        # iç kart / girişler
HOVER = "#232833"        # hover zemini
BORDER = "#252a36"       # ince kart kenarlığı
ACCENT = "#ff4d4d"       # ana vurgu (YouTube kırmızısı tonunda)
ACCENT_HOVER = "#e63e3e"
MUTED = "#8b93a7"        # ikincil metin
TEXT = "#e6e9f0"         # ana metin
OK = "#36d399"           # başarı / tamamlandı
WARN = "#f5a623"         # uyarı
STEP_COLORS = {
    Step.VIDEO: "#4f8cff",
    Step.AUDIO: "#39d98a",
    Step.SUBS: "#f5a623",
    Step.TRANSCRIBE: "#b06bff",
}

# Platform sekmeleri (şimdilik yalnızca görsel)
PLATFORMS = {
    "YouTube":   {"icon": "▶",  "color": "#ff3b3b", "hint": "YouTube bağlantısını yapıştırın…"},
    "Instagram": {"icon": "◎",  "color": "#d6249f", "hint": "Instagram reel / gönderi bağlantısı…"},
    "TikTok":    {"icon": "♪",  "color": "#00e7d8", "hint": "TikTok video bağlantısını yapıştırın…"},
}


_THUMB = None


def get_thumb():
    """Paylaşılan placeholder thumbnail (Tk kökü hazır olduktan sonra çağrılır)."""
    global _THUMB
    if _THUMB is None:
        _THUMB = ctk.CTkImage(light_image=placeholder_thumb(),
                              dark_image=placeholder_thumb(), size=(76, 44))
    return _THUMB


def human_views(n: int) -> str:
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n/1_000:.1f}B"
    return str(n)


def human_dur(sec: int) -> str:
    h, r = divmod(sec, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class TaskRow(ctk.CTkFrame):
    """Kuyruktaki tek bir video için satır: başlık, adım rozetleri, progress."""

    def __init__(self, master, task: Task, on_action=None):
        super().__init__(master, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        self.task = task
        self._on_action = on_action  # (task, "cancel"|"open"|"play") -> None
        self.grid_columnconfigure(2, weight=1)

        # sol: thumbnail (üstünde durum noktası)
        self.thumb = ctk.CTkLabel(self, image=get_thumb(), text="")
        self.thumb.grid(row=0, column=0, rowspan=2, padx=(12, 10), pady=12)

        self.dot = ctk.CTkLabel(self, text="●", width=16, text_color=MUTED,
                                font=ctk.CTkFont(size=14))
        self.dot.grid(row=0, column=1, rowspan=2, padx=(0, 6), pady=12)

        # başlık + alt bilgi
        self.title = ctk.CTkLabel(self, text=task.url, anchor="w",
                                  font=ctk.CTkFont(size=14, weight="bold"))
        self.title.grid(row=0, column=2, sticky="ew", padx=(0, 10), pady=(12, 0))

        self.sub = ctk.CTkLabel(self, text="Sırada bekliyor", anchor="w",
                                text_color=MUTED, font=ctk.CTkFont(size=12))
        self.sub.grid(row=1, column=2, sticky="ew", padx=(0, 10), pady=(0, 12))

        # adım rozetleri
        self.badges = ctk.CTkFrame(self, fg_color="transparent")
        self.badges.grid(row=0, column=3, rowspan=2, padx=8)
        self.badge_labels: dict[Step, ctk.CTkLabel] = {}
        for s in task.steps:
            b = ctk.CTkLabel(self.badges, text=s.label, width=70, height=24,
                             corner_radius=8, fg_color=CARD,
                             text_color=MUTED, font=ctk.CTkFont(size=11, weight="bold"))
            b.pack(side="left", padx=3)
            self.badge_labels[s] = b

        # yüzde
        self.pct = ctk.CTkLabel(self, text="0%", width=48,
                                font=ctk.CTkFont(size=13, weight="bold"))
        self.pct.grid(row=0, column=4, rowspan=2, padx=(6, 4))

        # satır aksiyon ikonları (duruma göre değişir)
        self.actions = ctk.CTkFrame(self, fg_color="transparent")
        self.actions.grid(row=0, column=5, rowspan=2, padx=(0, 10))

        # alt: progress bar (tüm satır boyunca)
        self.bar = ctk.CTkProgressBar(self, height=6, corner_radius=3,
                                      progress_color=ACCENT)
        self.bar.set(0)
        self.bar.grid(row=2, column=0, columnspan=6, sticky="ew",
                      padx=14, pady=(0, 12))

    def _icon(self, glyph, color, tip, action):
        b = ctk.CTkButton(self.actions, text=glyph, width=30, height=30,
                          corner_radius=8, fg_color=CARD, hover_color=HOVER,
                          text_color=color, font=ctk.CTkFont(size=14),
                          command=lambda: self._on_action and self._on_action(self.task, action))
        b.pack(side="left", padx=2)
        add_tip(b, tip)
        return b

    def _rebuild_actions(self):
        for w in self.actions.winfo_children():
            w.destroy()
        st = self.task.status
        if st in (Status.QUEUED, Status.FETCHING, Status.RUNNING, Status.PAUSED):
            self._icon("✕", MUTED, "İptal", "cancel")
        elif st == Status.DONE:
            self._icon("📂", "#4f8cff", "Klasörü aç", "open")
            self._icon("▶", OK, "Oynat", "play")

    _last_status = None

    def refresh(self):
        t = self.task
        if t.info and t.info.title:
            self.title.configure(text=t.info.title)

        if t.status != self._last_status:
            self._rebuild_actions()
            self._last_status = t.status

        # durum rengi
        color = {
            Status.QUEUED: MUTED, Status.FETCHING: WARN, Status.RUNNING: ACCENT,
            Status.PAUSED: WARN, Status.DONE: OK, Status.ERROR: ACCENT,
            Status.CANCELLED: MUTED,
        }[t.status]
        self.dot.configure(text_color=color)
        self.bar.configure(progress_color=OK if t.status == Status.DONE else ACCENT)
        self.bar.set(t.progress)
        self.pct.configure(text=f"{int(t.progress*100)}%")

        # alt satır metni
        if t.status == Status.RUNNING and t.current_step:
            self.sub.configure(
                text=f"{t.current_step.label} indiriliyor  •  {t.speed}  •  kalan {t.eta}")
        elif t.status == Status.DONE and t.info:
            self.sub.configure(
                text=f"{t.info.uploader}  •  {human_dur(t.info.duration)}  •  {human_views(t.info.views)} görüntülenme")
        else:
            self.sub.configure(text=t.status.label)

        # rozetler
        for s, b in self.badge_labels.items():
            st = t.step_state.get(s, "wait")
            if st == "done":
                b.configure(fg_color=STEP_COLORS[s], text_color="#0b0d12")
            elif st == "run":
                b.configure(fg_color=CARD, text_color=STEP_COLORS[s])
            elif st == "error":
                b.configure(fg_color=ACCENT, text_color="#fff")
            else:
                b.configure(fg_color=CARD, text_color=MUTED)


class OptionCard(ctk.CTkFrame):
    """Tek bir indirme tipi için tik + ayarları (katlanır his)."""

    def __init__(self, master, step: Step, switch_var, body_builder, tip: str = ""):
        super().__init__(master, fg_color=CARD, corner_radius=14,
                         border_width=1, border_color=BORDER)
        self.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=14, pady=(12, 4))
        head.grid_columnconfigure(1, weight=1)

        tag = ctk.CTkLabel(head, text="", width=6, height=22, corner_radius=3,
                           fg_color=STEP_COLORS[step])
        tag.grid(row=0, column=0, padx=(0, 10))

        self.sw = ctk.CTkSwitch(head, text=step.label, variable=switch_var,
                                onvalue=True, offvalue=False,
                                progress_color=STEP_COLORS[step],
                                font=ctk.CTkFont(size=14, weight="bold"),
                                command=self._toggle)
        self.sw.grid(row=0, column=1, sticky="w")
        if tip:
            add_tip(self.sw, tip)

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.grid(row=1, column=0, sticky="ew", padx=14, pady=(0, 12))
        body_builder(self.body)
        self._toggle()

    def _toggle(self):
        on = bool(self.sw.get())
        for w in self.body.winfo_children():
            try:
                w.configure(state="normal" if on else "disabled")
            except Exception:
                pass


class PlaylistDialog(ctk.CTkToplevel):
    """Playlist'ten video seçtiren modal (referans: multiple.png). Şimdilik sahte veri."""

    def __init__(self, master, title: str, items: list[dict], on_confirm):
        super().__init__(master)
        self.title("Playlist")
        self.geometry("560x560")
        self.configure(fg_color=BG)
        self.transient(master)
        self.grab_set()
        self.on_confirm = on_confirm
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        head = ctk.CTkLabel(self, text=f"Playlist: {title}", anchor="w",
                            font=ctk.CTkFont(size=17, weight="bold"))
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))

        lst = ctk.CTkScrollableFrame(self, fg_color=CARD, corner_radius=12)
        lst.grid(row=1, column=0, sticky="nsew", padx=16)
        lst.grid_columnconfigure(0, weight=1)

        self.vars: list[tuple[ctk.BooleanVar, dict]] = []
        for i, it in enumerate(items):
            var = ctk.BooleanVar(value=it.get("checked", True))
            self.vars.append((var, it))
            rowf = ctk.CTkFrame(lst, fg_color="transparent")
            rowf.grid(row=i, column=0, sticky="ew", pady=4, padx=6)
            rowf.grid_columnconfigure(2, weight=1)
            ctk.CTkCheckBox(rowf, text="", width=24, variable=var,
                            onvalue=True, offvalue=False,
                            command=self._update_count).grid(row=0, column=0, rowspan=2)
            ctk.CTkLabel(rowf, image=get_thumb(), text="").grid(
                row=0, column=1, rowspan=2, sticky="w", padx=(4, 10))
            ctk.CTkLabel(rowf, text=it["title"], anchor="w",
                         font=ctk.CTkFont(size=13, weight="bold")).grid(
                row=0, column=2, sticky="ew")
            ctk.CTkLabel(rowf, text=f"{it['uploader']}  •  {it['dur']}",
                         anchor="w", text_color=MUTED,
                         font=ctk.CTkFont(size=11)).grid(row=1, column=2, sticky="ew")

        # alt: container + kalite
        opts = ctk.CTkFrame(self, fg_color="transparent")
        opts.grid(row=2, column=0, sticky="ew", padx=18, pady=(12, 4))
        ctk.CTkLabel(opts, text="Container:", text_color=MUTED).pack(side="left")
        self.container = ctk.StringVar(value="mp4")
        ctk.CTkOptionMenu(opts, variable=self.container, width=100,
                          values=["mp4", "mkv", "webm"], fg_color=CARD,
                          button_color=CARD).pack(side="left", padx=(8, 20))
        ctk.CTkLabel(opts, text="Kalite:", text_color=MUTED).pack(side="left")
        self.quality = ctk.StringVar(value="En iyi")
        ctk.CTkOptionMenu(opts, variable=self.quality, width=120,
                          values=["En iyi", "1080p", "720p", "480p"], fg_color=CARD,
                          button_color=CARD).pack(side="left", padx=8)

        # alt: butonlar
        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.grid(row=3, column=0, sticky="e", padx=18, pady=(8, 16))
        self.dl_btn = ctk.CTkButton(btns, text="İNDİR", fg_color=ACCENT,
                                    hover_color=ACCENT_HOVER, width=140,
                                    font=ctk.CTkFont(size=13, weight="bold"),
                                    command=self._confirm)
        self.dl_btn.pack(side="left", padx=6)
        ctk.CTkButton(btns, text="VAZGEÇ", fg_color=CARD, hover_color=HOVER,
                      width=100, command=self.destroy).pack(side="left")
        self._update_count()

    def _update_count(self):
        n = sum(1 for v, _ in self.vars if v.get())
        self.dl_btn.configure(text=f"İNDİR ({n})",
                              state="normal" if n else "disabled")

    def _confirm(self):
        chosen = [it for v, it in self.vars if v.get()]
        self.on_confirm(chosen)
        self.destroy()


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} v{VERSION}")
        self.geometry("1060x720")
        self.minsize(900, 600)
        self.configure(fg_color=BG)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.q: queue.Queue[Task] = queue.Queue()
        self.engine = FakeEngine(on_update=self.q.put)
        self.rows: dict[int, TaskRow] = {}

        self._build_nav()

        # İndirici görünümü (sidebar + main) tek çerçevede
        self.dl_view = ctk.CTkFrame(self, fg_color="transparent")
        self.dl_view.grid_columnconfigure(1, weight=1)
        self.dl_view.grid_rowconfigure(0, weight=1)

        # Video parçalama görünümü
        self.split_view = ctk.CTkFrame(self, fg_color="transparent")
        self.split_view.grid_columnconfigure(1, weight=1)
        self.split_view.grid_rowconfigure(0, weight=1)

        # Altyazı ayıklama görünümü
        self.subs_view = ctk.CTkFrame(self, fg_color="transparent")
        self.subs_view.grid_columnconfigure(1, weight=1)
        self.subs_view.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_main()
        self._build_split()
        self._build_subs()
        self._subs_source_changed()
        self._set_platform("YouTube", announce=False)
        self._show_view("download")
        self.after(60, self._drain_queue)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ----- üst navigasyon -------------------------------------------
    def _build_nav(self):
        nav = ctk.CTkFrame(self, fg_color=CARD, corner_radius=0, height=56)
        nav.grid(row=0, column=0, sticky="ew")
        nav.grid_propagate(False)
        nav.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(nav, text="▶", text_color=ACCENT,
                     font=ctk.CTkFont(size=22, weight="bold")).grid(
            row=0, column=0, padx=(18, 6), pady=10)
        ctk.CTkLabel(nav, text=APP_NAME,
                     font=ctk.CTkFont(size=16, weight="bold")).grid(
            row=0, column=1, pady=10)
        ctk.CTkLabel(nav, text=f"v{VERSION}", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=0, column=2, sticky="w",
                                                     padx=(8, 0), pady=10)

        self.view_nav = ctk.CTkSegmentedButton(
            nav, values=["İndirici", "Video Parçalama", "Altyazı Ayıkla"],
            command=self._nav_changed, selected_color=ACCENT,
            selected_hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=13, weight="bold"))
        self.view_nav.set("İndirici")
        self.view_nav.grid(row=0, column=3, padx=18, pady=10)
        add_tip(self.view_nav, "Çalışma alanları arasında geçiş: indirme, "
                               "videoyu kareye bölme, altyazı çıkarma.")

    def _nav_changed(self, val):
        self._show_view({"Video Parçalama": "split",
                         "Altyazı Ayıkla": "subs"}.get(val, "download"))

    def _show_view(self, which: str):
        self.dl_view.grid_forget()
        self.split_view.grid_forget()
        self.subs_view.grid_forget()
        {"split": self.split_view, "subs": self.subs_view}.get(
            which, self.dl_view).grid(row=1, column=0, sticky="nsew")

    # ----- ortak: güvenlik gecikmesi kartı --------------------------
    def _delay_card(self, parent, var, kind: str):
        """Toplu işlerde iki iş arası bekleme süresi (0–60 sn)."""
        card = ctk.CTkFrame(parent, fg_color=CARD2, corner_radius=14,
                            border_width=1, border_color=BORDER)
        card.grid_columnconfigure(0, weight=1)
        lbl = ctk.CTkLabel(card, text="", font=ctk.CTkFont(size=13, weight="bold"))
        lbl.grid(row=0, column=0, sticky="w", padx=12, pady=(10, 2))
        word = "İki indirme arası" if kind == "download" else "İki işlem arası"

        def on_change(_=None):
            v = int(round(var.get()))
            lbl.configure(text=f"{word}: " + ("bekleme yok" if v == 0
                                              else f"{v} sn bekle"))

        sld = ctk.CTkSlider(card, from_=0, to=60, number_of_steps=60, variable=var,
                            progress_color=ACCENT, button_color=ACCENT,
                            button_hover_color=ACCENT_HOVER, command=on_change)
        sld.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 2))
        ends = ctk.CTkFrame(card, fg_color="transparent")
        ends.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 6))
        ends.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(ends, text="0 sn", text_color=MUTED,
                     font=ctk.CTkFont(size=10)).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(ends, text="60 sn", text_color=MUTED,
                     font=ctk.CTkFont(size=10)).grid(row=0, column=2, sticky="e")
        ctk.CTkLabel(card,
                     text="Toplu işte bir iş bitince sıradaki bu kadar sonra başlar.",
                     text_color=MUTED, font=ctk.CTkFont(size=10), justify="left",
                     wraplength=280).grid(row=3, column=0, sticky="w",
                                          padx=12, pady=(0, 12))
        add_tip(sld, "Sunucu tarafından bot gibi algılanıp engellenme riskini "
                     "azaltır. 0 = aralıksız, ardı ardına.")
        on_change()
        return card

    # ----- sol panel: seçenekler ------------------------------------
    def _build_sidebar(self):
        side = ctk.CTkScrollableFrame(self.dl_view, width=330, fg_color=CARD,
                                      corner_radius=0)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(side, text="İndirme seçenekleri",
                     font=ctk.CTkFont(size=15, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=16, pady=(18, 2))
        ctk.CTkLabel(side, text="İndirilecek içerik tiplerini seçin",
                     text_color=MUTED, font=ctk.CTkFont(size=12)).grid(
            row=1, column=0, sticky="w", padx=16, pady=(0, 12))

        # değişkenler
        self.v_video = ctk.BooleanVar(value=True)
        self.v_audio = ctk.BooleanVar(value=True)
        self.v_subs = ctk.BooleanVar(value=False)
        self.v_trans = ctk.BooleanVar(value=False)
        self.opt_vquality = ctk.StringVar(value="En iyi")
        self.opt_vformat = ctk.StringVar(value="mp4")
        self.opt_aformat = ctk.StringVar(value="mp3")
        self.opt_abitrate = ctk.StringVar(value="192 kbps")
        self.opt_subslang = ctk.StringVar(value="Türkçe")
        self.opt_subsfmt = ctk.StringVar(value="srt")
        self.opt_model = ctk.StringVar(value="small")
        self.opt_translang = ctk.StringVar(value="Otomatik")
        self.dl_delay = ctk.DoubleVar(value=3)

        r = 2
        OptionCard(side, Step.VIDEO, self.v_video, self._video_body,
                   tip="Görüntü + sesi birlikte indirir. Kalite ve kabı aşağıdan seçin."
                   ).grid(row=r, column=0, sticky="ew", padx=12, pady=6); r += 1
        OptionCard(side, Step.AUDIO, self.v_audio, self._audio_body,
                   tip="Yalnızca ses parçasını ayıklar (mp3, m4a, wav…)."
                   ).grid(row=r, column=0, sticky="ew", padx=12, pady=6); r += 1
        OptionCard(side, Step.SUBS, self.v_subs, self._subs_body,
                   tip="Videodaki hazır altyazıyı indirir (srt/vtt/ass)."
                   ).grid(row=r, column=0, sticky="ew", padx=12, pady=6); r += 1
        OptionCard(side, Step.TRANSCRIBE, self.v_trans, self._trans_body,
                   tip="Sesi metne çevirip .txt kaydeder (Whisper)."
                   ).grid(row=r, column=0, sticky="ew", padx=12, pady=6); r += 1

        # toplu indirmede güvenlik gecikmesi
        self._delay_card(side, self.dl_delay, "download").grid(
            row=r, column=0, sticky="ew", padx=12, pady=6); r += 1

        # çıktı klasörü
        out = ctk.CTkFrame(side, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        out.grid(row=r, column=0, sticky="ew", padx=12, pady=(12, 6)); r += 1
        out.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(out, text="Kayıt klasörü", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w",
                                                     padx=12, pady=(10, 2))
        self.out_dir = ctk.StringVar(
            value=os.path.join(os.path.expanduser("~"), "Downloads"))
        row2 = ctk.CTkFrame(out, fg_color="transparent")
        row2.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))
        row2.grid_columnconfigure(0, weight=1)
        ctk.CTkEntry(row2, textvariable=self.out_dir).grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(row2, text="Gözat", width=60, fg_color=CARD,
                      hover_color=HOVER, command=self._browse
                      ).grid(row=0, column=1, padx=(8, 0))

        ctk.CTkLabel(side,
                     text="Her video ayrı klasöre iner.\nVideo, ses ve transkript aynı adı taşır.",
                     text_color=MUTED, justify="left",
                     font=ctk.CTkFont(size=11)).grid(row=r, column=0, sticky="w",
                                                     padx=16, pady=(4, 16))

    def _video_body(self, p):
        p.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkLabel(p, text="Kalite", text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(p, text="Format", text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=0, column=1, sticky="w")
        q = ctk.CTkOptionMenu(p, variable=self.opt_vquality,
                              values=["En iyi", "1080p", "720p", "480p"],
                              fg_color=CARD2, button_color=CARD2,
                              button_hover_color=HOVER, dropdown_hover_color=HOVER)
        q.grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=4)
        add_tip(q, "En iyi: kaynakta bulunan en yüksek çözünürlük. "
                   "Sabit bir değer seçersen o çözünürlüğe en yakını indirilir.")
        ctk.CTkOptionMenu(p, variable=self.opt_vformat,
                          values=["mp4", "mkv", "webm"],
                          fg_color=CARD2, button_color=CARD2,
                          button_hover_color=HOVER, dropdown_hover_color=HOVER
                          ).grid(row=1, column=1, sticky="ew", pady=4)

    def _audio_body(self, p):
        p.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkLabel(p, text="Format", text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(p, text="Bit hızı", text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=0, column=1, sticky="w")
        ctk.CTkOptionMenu(p, variable=self.opt_aformat,
                          values=["mp3", "m4a", "wav", "opus"],
                          fg_color=CARD2, button_color=CARD2,
                          button_hover_color=HOVER, dropdown_hover_color=HOVER
                          ).grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=4)
        ctk.CTkOptionMenu(p, variable=self.opt_abitrate,
                          values=["128 kbps", "192 kbps", "256 kbps", "320 kbps"],
                          fg_color=CARD2, button_color=CARD2,
                          button_hover_color=HOVER, dropdown_hover_color=HOVER
                          ).grid(row=1, column=1, sticky="ew", pady=4)

    def _subs_body(self, p):
        p.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkLabel(p, text="Dil", text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(p, text="Biçim", text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=0, column=1, sticky="w")
        ctk.CTkOptionMenu(p, variable=self.opt_subslang,
                          values=["Türkçe", "İngilizce", "Otomatik", "Tümü"],
                          fg_color=CARD2, button_color=CARD2,
                          button_hover_color=HOVER, dropdown_hover_color=HOVER
                          ).grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=4)
        ctk.CTkOptionMenu(p, variable=self.opt_subsfmt,
                          values=["srt", "vtt", "ass"],
                          fg_color=CARD2, button_color=CARD2,
                          button_hover_color=HOVER, dropdown_hover_color=HOVER
                          ).grid(row=1, column=1, sticky="ew", pady=4)

    def _trans_body(self, p):
        p.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkLabel(p, text="Whisper modeli", text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(p, text="Dil", text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(row=0, column=1, sticky="w")
        m = ctk.CTkOptionMenu(p, variable=self.opt_model,
                              values=["tiny", "base", "small", "medium", "large"],
                              fg_color=CARD2, button_color=CARD2,
                              button_hover_color=HOVER, dropdown_hover_color=HOVER)
        m.grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=4)
        add_tip(m, "Büyük model = daha doğru ama daha yavaş ve daha çok RAM. "
                   "tiny/base hızlı, small dengeli, medium/large en doğru.")
        ctk.CTkOptionMenu(p, variable=self.opt_translang,
                          values=["Otomatik", "Türkçe", "İngilizce"],
                          fg_color=CARD2, button_color=CARD2,
                          button_hover_color=HOVER, dropdown_hover_color=HOVER
                          ).grid(row=1, column=1, sticky="ew", pady=4)
        ctk.CTkLabel(p, text="Ses, metne çevrilip .txt olarak kaydedilir.",
                     text_color=MUTED, font=ctk.CTkFont(size=10), justify="left"
                     ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))

    # ----- sağ panel: giriş + kuyruk --------------------------------
    def _build_main(self):
        main = ctk.CTkFrame(self.dl_view, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(4, weight=1)

        # platform sekmeleri
        self.platform = "YouTube"
        tabs = ctk.CTkFrame(main, fg_color="transparent")
        tabs.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 0))
        self.tab_btns: dict[str, ctk.CTkButton] = {}
        for i, (name, meta) in enumerate(PLATFORMS.items()):
            b = ctk.CTkButton(
                tabs, text=f"  {meta['icon']}  {name}", height=40, width=150,
                corner_radius=10, anchor="center",
                fg_color=CARD, hover_color=HOVER, text_color=MUTED,
                font=ctk.CTkFont(size=14, weight="bold"),
                command=lambda n=name: self._set_platform(n))
            b.grid(row=0, column=i, padx=(0, 8))
            add_tip(b, f"{name} kaynağına geç")
            self.tab_btns[name] = b
        self._sep = ctk.CTkFrame(main, height=2, fg_color=CARD)
        self._sep.grid(row=1, column=0, sticky="ew", padx=20, pady=(10, 0))

        # üst mod seçici
        top = ctk.CTkFrame(main, fg_color="transparent")
        top.grid(row=2, column=0, sticky="ew", padx=20, pady=(14, 8))
        top.grid_columnconfigure(1, weight=1)
        self.mode = ctk.CTkSegmentedButton(
            top, values=["Tekli", "Toplu"], command=self._mode_changed,
            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER)
        self.mode.set("Tekli")
        self.mode.grid(row=0, column=0, sticky="w")
        add_tip(self.mode, "Tekli: tek bağlantı. Toplu: her satıra bir bağlantı "
                           "yapıştırıp hepsini birden ekle.")

        self.counter = ctk.CTkLabel(top, text="0 video kuyrukta",
                                    text_color=MUTED, font=ctk.CTkFont(size=12))
        self.counter.grid(row=0, column=1, sticky="e")

        # giriş kutusu
        inbox = ctk.CTkFrame(main, fg_color=CARD, corner_radius=14,
                             border_width=1, border_color=BORDER)
        inbox.grid(row=3, column=0, sticky="ew", padx=20, pady=8)
        inbox.grid_columnconfigure(0, weight=1)

        self.single_entry = ctk.CTkEntry(
            inbox, placeholder_text="YouTube bağlantısını yapıştırın…",
            height=44, font=ctk.CTkFont(size=14))
        self.single_entry.grid(row=0, column=0, sticky="ew", padx=14, pady=14)

        self.batch_box = ctk.CTkTextbox(inbox, height=120,
                                        font=ctk.CTkFont(size=13))
        self.batch_box.insert("1.0", "")
        # başlangıçta gizli; mod değişince gösterilecek

        self.add_btn = ctk.CTkButton(
            inbox, text="＋  Kuyruğa ekle", height=44, width=160,
            fg_color=ACCENT, hover_color=ACCENT_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"), command=self._add)
        self.add_btn.grid(row=0, column=1, padx=(0, 14), pady=14)
        add_tip(self.add_btn, "Seçili indirme tipleriyle bağlantıyı kuyruğa ekler.")

        # playlist'ten seç (yalnızca Toplu modda görünür)
        self.pl_btn = ctk.CTkButton(
            inbox, text="📃  Playlist'ten seç…", height=34, fg_color="transparent",
            hover_color=HOVER, text_color=MUTED, anchor="w",
            font=ctk.CTkFont(size=12), command=self._open_playlist)
        add_tip(self.pl_btn, "Bir playlist bağlantısındaki videoları listeleyip "
                             "tek tek seçmeni sağlar.")

        # alt eylem çubuğu
        bar = ctk.CTkFrame(main, fg_color="transparent")
        bar.grid(row=5, column=0, sticky="ew", padx=20, pady=(8, 16))
        self.start_btn = ctk.CTkButton(
            bar, text="▶  Tümünü indir", height=42, fg_color=OK,
            hover_color="#2fb574", text_color="#07130d",
            font=ctk.CTkFont(size=14, weight="bold"), command=self._start_all)
        self.start_btn.pack(side="left")
        add_tip(self.start_btn, "Kuyruktaki bekleyen tüm videoları indirmeye başlar.")
        clr = ctk.CTkButton(bar, text="Temizle", height=42, width=90, fg_color=CARD,
                            hover_color=HOVER, command=self._clear)
        clr.pack(side="left", padx=8)
        add_tip(clr, "Tamamlanan / iptal edilen satırları listeden kaldırır.")

        # kuyruk listesi
        self.list = ctk.CTkScrollableFrame(main, fg_color="transparent",
                                           label_text="İndirme kuyruğu",
                                           label_fg_color=CARD)
        self.list.grid(row=4, column=0, sticky="nsew", padx=20, pady=8)
        self.list.grid_columnconfigure(0, weight=1)

        self.empty = ctk.CTkLabel(
            self.list,
            text="Henüz video yok.\nBir bağlantı ekleyip “Kuyruğa ekle”ye basın.",
            text_color=MUTED, justify="center", font=ctk.CTkFont(size=13))
        self.empty.grid(row=0, column=0, pady=60)

    def _set_platform(self, name: str, announce: bool = True):
        self.platform = name
        meta = PLATFORMS[name]
        for n, b in self.tab_btns.items():
            if n == name:
                b.configure(fg_color=meta["color"], text_color="#0b0d12")
            else:
                b.configure(fg_color=CARD, text_color=MUTED)
        self._sep.configure(fg_color=meta["color"])
        self.single_entry.configure(placeholder_text=meta["hint"])
        # vurgu rengini platforma göre güncelle
        self.add_btn.configure(fg_color=meta["color"])
        self.mode.configure(selected_color=meta["color"])
        if announce:
            self._toast(f"{name} seçildi (şimdilik yalnızca arayüz)")

    # ================= VIDEO PARÇALAMA GÖRÜNÜMÜ =====================
    def _build_split(self):
        import core.frames as F
        self._F = F

        # durum değişkenleri
        self.sp_format = ctk.StringVar(value="PNG")
        self.sp_size = ctk.StringVar(value="1024 px")
        self.sp_freq = ctk.DoubleVar(value=5)
        self.sp_out = ctk.StringVar(
            value=os.path.join(os.path.expanduser("~"), "Downloads", "frames"))
        self.sp_delay = ctk.DoubleVar(value=3)
        self.sp_videos: list[dict] = []
        self.sp_video_rows: dict[str, ctk.CTkFrame] = {}

        # --- sol ayar paneli ---
        side = ctk.CTkScrollableFrame(self.split_view, width=330, fg_color=CARD,
                                      corner_radius=0)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(side, text="Çıktı ayarları",
                     font=ctk.CTkFont(size=15, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=16, pady=(18, 2))
        ctk.CTkLabel(side, text="Videoları kareye böl", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=1, column=0, sticky="w",
                                                     padx=16, pady=(0, 12))

        # format kartı
        fc = ctk.CTkFrame(side, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        fc.grid(row=2, column=0, sticky="ew", padx=12, pady=6)
        fc.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(fc, text="Görsel formatı", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w",
                                                     padx=12, pady=(10, 4))
        seg = ctk.CTkSegmentedButton(
            fc, values=["PNG", "JPG", "WEBP"], variable=self.sp_format,
            command=lambda _=None: self._split_estimate(),
            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER)
        seg.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 6))
        add_tip(seg, "PNG: kayıpsız, en büyük dosya. JPG/WEBP: çok daha küçük, "
                     "yapay zekaya görsel göndermek için ideal.")
        ctk.CTkLabel(fc, text="PNG kayıpsız • JPG/WEBP yapay zeka için kompakt",
                     text_color=MUTED, font=ctk.CTkFont(size=10), justify="left",
                     wraplength=280).grid(row=2, column=0, sticky="w",
                                          padx=12, pady=(0, 12))

        # boyut kartı
        sc = ctk.CTkFrame(side, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        sc.grid(row=3, column=0, sticky="ew", padx=12, pady=6)
        sc.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(sc, text="Çıktı boyutu (en uzun kenar)", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w",
                                                     padx=12, pady=(10, 4))
        sz = ctk.CTkOptionMenu(sc, variable=self.sp_size,
                               values=list(F.SIZES.keys()), fg_color=CARD,
                               button_color=CARD, button_hover_color=HOVER,
                               dropdown_hover_color=HOVER,
                               command=lambda _=None: self._split_estimate())
        sz.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))
        add_tip(sz, "Kareler bu uzun kenara göre küçültülür. Küçük boyut = "
                    "daha az yer; 768–1024 px çoğu görsel-AI modeli için yeterli.")

        # sıklık kartı (kaydırılabilir 1-30 sn)
        qc = ctk.CTkFrame(side, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        qc.grid(row=4, column=0, sticky="ew", padx=12, pady=6)
        qc.grid_columnconfigure(0, weight=1)
        self.sp_freq_lbl = ctk.CTkLabel(
            qc, text="Her 5 sn'de bir kare", font=ctk.CTkFont(size=13, weight="bold"))
        self.sp_freq_lbl.grid(row=0, column=0, sticky="w", padx=12, pady=(10, 2))
        sld = ctk.CTkSlider(qc, from_=1, to=30, number_of_steps=29,
                            variable=self.sp_freq, progress_color=ACCENT,
                            button_color=ACCENT, button_hover_color=ACCENT_HOVER,
                            command=self._split_freq_changed)
        sld.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 2))
        add_tip(sld, "Kaç saniyede bir kare alınacağı. Küçük değer = daha sık "
                     "kare, daha çok dosya. Sürükleyerek 1–30 sn ayarla.")
        ends = ctk.CTkFrame(qc, fg_color="transparent")
        ends.grid(row=2, column=0, sticky="ew", padx=12, pady=(0, 12))
        ends.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(ends, text="1 sn", text_color=MUTED,
                     font=ctk.CTkFont(size=10)).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(ends, text="30 sn", text_color=MUTED,
                     font=ctk.CTkFont(size=10)).grid(row=0, column=2, sticky="e")

        # çıktı klasörü
        oc = ctk.CTkFrame(side, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        oc.grid(row=5, column=0, sticky="ew", padx=12, pady=(12, 6))
        oc.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(oc, text="Kayıt klasörü", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w",
                                                     padx=12, pady=(10, 2))
        rr = ctk.CTkFrame(oc, fg_color="transparent")
        rr.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))
        rr.grid_columnconfigure(0, weight=1)
        ctk.CTkEntry(rr, textvariable=self.sp_out).grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(rr, text="Gözat", width=60, fg_color=CARD, hover_color=HOVER,
                      command=self._split_browse).grid(row=0, column=1, padx=(8, 0))

        # toplu işte güvenlik gecikmesi
        self._delay_card(side, self.sp_delay, "process").grid(
            row=6, column=0, sticky="ew", padx=12, pady=6)

        ctk.CTkLabel(
            side,
            text=("Her video kendi klasörüne iner:\n"
                  "  <ad>_frames/\n"
                  "  frame_0001_t0m05s.png …\n"
                  "Ayrıca frames.json (zaman damgaları)\n"
                  "yapay zekanın okuması için yazılır."),
            text_color=MUTED, justify="left",
            font=ctk.CTkFont(size=11)).grid(row=7, column=0, sticky="w",
                                            padx=16, pady=(4, 16))

        # --- sağ ana alan ---
        main = ctk.CTkFrame(self.split_view, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(2, weight=1)

        top = ctk.CTkFrame(main, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=20, pady=(18, 8))
        top.grid_columnconfigure(1, weight=1)
        sp_pick = ctk.CTkButton(top, text="＋  Video seç", height=42, width=160,
                                fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                font=ctk.CTkFont(size=14, weight="bold"),
                                command=self._split_pick)
        sp_pick.grid(row=0, column=0, sticky="w")
        add_tip(sp_pick, "Bilgisayarından bir veya birden çok video seç "
                         "(tekli/çoklu).")
        self.sp_count_lbl = ctk.CTkLabel(top, text="0 video seçili",
                                         text_color=MUTED, font=ctk.CTkFont(size=12))
        self.sp_count_lbl.grid(row=0, column=1, sticky="e")

        # tahmin bandı
        est = ctk.CTkFrame(main, fg_color=CARD, corner_radius=14,
                           border_width=1, border_color=BORDER)
        est.grid(row=1, column=0, sticky="ew", padx=20, pady=6)
        est.grid_columnconfigure(0, weight=1)
        self.sp_est_lbl = ctk.CTkLabel(
            est, text="Video seçince tahmini kare sayısı ve klasör boyutu burada görünür.",
            font=ctk.CTkFont(size=14, weight="bold"), anchor="w")
        self.sp_est_lbl.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 2))
        add_tip(est, "İşlem başlamadan önce mevcut ayarlarla oluşacak toplam kare "
                     "sayısı ve yaklaşık klasör boyutu. Ayarları değiştirdikçe güncellenir.")
        self.sp_est_sub = ctk.CTkLabel(
            est, text="", text_color=MUTED, anchor="w", font=ctk.CTkFont(size=12))
        self.sp_est_sub.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 12))

        # video listesi
        self.sp_list = ctk.CTkScrollableFrame(
            main, fg_color="transparent", label_text="Seçili videolar",
            label_fg_color=CARD)
        self.sp_list.grid(row=2, column=0, sticky="nsew", padx=20, pady=8)
        self.sp_list.grid_columnconfigure(0, weight=1)
        self.sp_empty = ctk.CTkLabel(
            self.sp_list,
            text="Henüz video yok.\n“Video seç” ile bir veya birkaç video ekleyin.",
            text_color=MUTED, justify="center", font=ctk.CTkFont(size=13))
        self.sp_empty.grid(row=0, column=0, pady=60)

        # alt eylem
        bar = ctk.CTkFrame(main, fg_color="transparent")
        bar.grid(row=3, column=0, sticky="ew", padx=20, pady=(8, 16))
        self.sp_start = ctk.CTkButton(
            bar, text="▶  Kareleri çıkar", height=42, fg_color=OK,
            hover_color="#2fb574", text_color="#07130d",
            font=ctk.CTkFont(size=14, weight="bold"), command=self._split_start)
        self.sp_start.pack(side="left")
        add_tip(self.sp_start, "Seçili videoları, belirlenen sıklıkta karelere böler "
                               "ve her birini kendi klasörüne kaydeder.")
        sp_clr = ctk.CTkButton(bar, text="Temizle", height=42, width=90, fg_color=CARD,
                               hover_color=HOVER, command=self._split_clear)
        sp_clr.pack(side="left", padx=8)
        add_tip(sp_clr, "Seçili video listesini boşaltır.")

    def _split_freq_changed(self, _=None):
        v = int(round(self.sp_freq.get()))
        self.sp_freq_lbl.configure(text=f"Her {v} sn'de bir kare")
        self._split_estimate()

    def _split_browse(self):
        from tkinter import filedialog
        d = filedialog.askdirectory(initialdir=self.sp_out.get())
        if d:
            self.sp_out.set(d)

    def _split_pick(self):
        from tkinter import filedialog
        paths = filedialog.askopenfilenames(
            title="Video(lar) seç",
            filetypes=[("Video", "*.mp4 *.mkv *.webm *.mov *.avi *.flv *.m4v"),
                       ("Tümü", "*.*")])
        for p in paths:
            if any(v["path"] == p for v in self.sp_videos):
                continue
            dur = self._F.probe_duration(p)
            self.sp_videos.append({"path": p, "name": os.path.basename(p),
                                   "duration": dur})
        self._split_rebuild()

    def _split_add_demo(self, items):
        """Test/demo için süresi bilinen video eklemek."""
        for it in items:
            self.sp_videos.append(it)
        self._split_rebuild()

    def _split_rebuild(self):
        for w in self.sp_list.winfo_children():
            if w is not self.sp_empty:
                w.destroy()
        self.sp_video_rows.clear()
        if not self.sp_videos:
            self.sp_empty.grid(row=0, column=0, pady=60)
        else:
            self.sp_empty.grid_remove()
            for i, v in enumerate(self.sp_videos):
                self.sp_video_rows[v["path"]] = self._split_video_row(i, v)
        self.sp_count_lbl.configure(text=f"{len(self.sp_videos)} video seçili")
        self._split_estimate()

    def _split_video_row(self, i, v):
        f = ctk.CTkFrame(self.sp_list, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        f.grid(row=i, column=0, sticky="ew", pady=5, padx=4)
        f.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(f, image=get_thumb(), text="").grid(
            row=0, column=0, rowspan=2, padx=(12, 10), pady=12)
        ctk.CTkLabel(f, text=v["name"], anchor="w",
                     font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=1, sticky="ew", padx=(0, 10), pady=(12, 0))
        dur = v["duration"]
        if dur > 0:
            n = self._F.frame_count(dur, int(round(self.sp_freq.get())))
            info = f"Süre {self._F.mmss(dur)}  •  bu videodan {n} kare"
        else:
            info = "Süre okunamadı (ffprobe yok) — tahmine katılmadı"
        ctk.CTkLabel(f, text=info, anchor="w", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(
            row=1, column=1, sticky="ew", padx=(0, 10), pady=(0, 12))
        ctk.CTkButton(f, text="✕", width=30, height=30, corner_radius=8,
                      fg_color=CARD, hover_color=CARD, text_color=MUTED,
                      command=lambda p=v["path"]: self._split_remove(p)).grid(
            row=0, column=2, rowspan=2, padx=(0, 12))
        return f

    def _split_remove(self, path):
        self.sp_videos = [v for v in self.sp_videos if v["path"] != path]
        self._split_rebuild()

    def _split_estimate(self):
        interval = int(round(self.sp_freq.get()))
        durs = [v["duration"] for v in self.sp_videos if v["duration"] > 0]
        if not durs:
            self.sp_est_lbl.configure(
                text="Video seçince tahmini kare sayısı ve klasör boyutu burada görünür.")
            self.sp_est_sub.configure(text="")
            return
        frames, mb = self._F.estimate(durs, interval, self.sp_format.get(),
                                      self.sp_size.get())
        size_txt = f"{mb:.0f} MB" if mb >= 1 else f"{mb*1024:.0f} KB"
        self.sp_est_lbl.configure(
            text=f"≈ {frames} kare  •  ~{size_txt}  ({len(durs)} video)")
        self.sp_est_sub.configure(
            text=(f"Her {interval} sn'de bir  •  {self.sp_format.get()}  •  "
                  f"{self.sp_size.get()}  •  video başına ayrı klasör"))

    def _split_start(self):
        if not self.sp_videos:
            self._toast_split("Önce video seçin")
            return
        self._toast_split("Kare çıkarma motoru eklenince çalışacak (şimdilik arayüz)")

    def _split_clear(self):
        self.sp_videos.clear()
        self._split_rebuild()

    def _toast_split(self, msg):
        self.sp_count_lbl.configure(text=msg, text_color=WARN)
        self.after(2400, lambda: self.sp_count_lbl.configure(
            text_color=MUTED, text=f"{len(self.sp_videos)} video seçili"))

    # ================= ALTYAZI AYIKLAMA GÖRÜNÜMÜ ====================
    def _build_subs(self):
        self.su_source = ctk.StringVar(value="Gömülü ayıkla")
        self.su_fallback = ctk.BooleanVar(value=True)
        self.su_format = ctk.StringVar(value="srt")
        self.su_lang = ctk.StringVar(value="Otomatik")
        self.su_model = ctk.StringVar(value="small")
        self.su_out = ctk.StringVar(
            value=os.path.join(os.path.expanduser("~"), "Downloads", "altyazi"))
        self.su_delay = ctk.DoubleVar(value=3)
        self.su_videos: list[dict] = []

        # --- sol ayar paneli ---
        side = ctk.CTkScrollableFrame(self.subs_view, width=330, fg_color=CARD,
                                      corner_radius=0)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(side, text="Altyazı ayarları",
                     font=ctk.CTkFont(size=15, weight="bold")).grid(
            row=0, column=0, sticky="w", padx=16, pady=(18, 2))
        ctk.CTkLabel(side, text="Video veya sesten altyazı çıkar", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=1, column=0, sticky="w",
                                                     padx=16, pady=(0, 12))

        # kaynak kartı
        sc = ctk.CTkFrame(side, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        sc.grid(row=2, column=0, sticky="ew", padx=12, pady=6)
        sc.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(sc, text="Kaynak", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w",
                                                     padx=12, pady=(10, 4))
        self.su_source_seg = ctk.CTkSegmentedButton(
            sc, values=["Gömülü ayıkla", "Sesten çıkart"], variable=self.su_source,
            command=self._subs_source_changed, selected_color=ACCENT,
            selected_hover_color=ACCENT_HOVER)
        self.su_source_seg.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 6))
        add_tip(self.su_source_seg,
                "Gömülü ayıkla: dosyanın içindeki hazır altyazıyı çıkarır (yalnızca "
                "video). Sesten çıkart: konuşmayı tanıyıp altyazı üretir (Whisper).")
        self.su_source_note = ctk.CTkLabel(
            sc, text="Videonun içindeki hazır altyazı akışını çıkarır.",
            text_color=MUTED, font=ctk.CTkFont(size=10), justify="left",
            wraplength=280)
        self.su_source_note.grid(row=2, column=0, sticky="w", padx=12, pady=(0, 6))
        self.su_fallback_chk = ctk.CTkCheckBox(
            sc, text="Önce gömülü dene, yoksa sesten çıkart",
            variable=self.su_fallback, onvalue=True, offvalue=False,
            checkbox_width=20, checkbox_height=20, fg_color=ACCENT,
            hover_color=ACCENT_HOVER, font=ctk.CTkFont(size=12),
            command=self._subs_source_changed)
        self.su_fallback_chk.grid(row=3, column=0, sticky="w", padx=12, pady=(0, 12))
        add_tip(self.su_fallback_chk,
                "Açıkken: önce gömülü altyazı aranır; dosyada yoksa otomatik olarak "
                "sesten üretime (Whisper) geçilir. Böylece her dosyadan altyazı çıkar.")

        # format kartı
        fc = ctk.CTkFrame(side, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        fc.grid(row=3, column=0, sticky="ew", padx=12, pady=6)
        fc.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(fc, text="Altyazı formatı", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w",
                                                     padx=12, pady=(10, 4))
        fseg = ctk.CTkSegmentedButton(
            fc, values=["srt", "vtt", "txt"], variable=self.su_format,
            selected_color=ACCENT, selected_hover_color=ACCENT_HOVER)
        fseg.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))
        add_tip(fseg, "srt/vtt: zaman kodlu altyazı (oynatıcılar için). "
                      "txt: yalnızca düz metin (yapay zeka / not için).")

        # dil kartı
        lc = ctk.CTkFrame(side, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        lc.grid(row=4, column=0, sticky="ew", padx=12, pady=6)
        lc.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(lc, text="Dil", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w",
                                                     padx=12, pady=(10, 4))
        ctk.CTkOptionMenu(lc, variable=self.su_lang,
                          values=["Otomatik", "Türkçe", "İngilizce", "Tümü"],
                          fg_color=CARD, button_color=CARD,
                          button_hover_color=HOVER, dropdown_hover_color=HOVER).grid(
            row=1, column=0, sticky="ew", padx=12, pady=(0, 12))

        # whisper modeli (sadece "Sesten üret"te etkin)
        self.su_model_card = ctk.CTkFrame(side, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        self.su_model_card.grid(row=5, column=0, sticky="ew", padx=12, pady=6)
        self.su_model_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.su_model_card, text="Whisper modeli", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w",
                                                     padx=12, pady=(10, 4))
        self.su_model_menu = ctk.CTkOptionMenu(
            self.su_model_card, variable=self.su_model,
            values=["tiny", "base", "small", "medium", "large"],
            fg_color=CARD, button_color=CARD,
                          button_hover_color=HOVER, dropdown_hover_color=HOVER)
        self.su_model_menu.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))
        add_tip(self.su_model_menu,
                "Sesten üretimde kullanılır. Büyük model daha doğru ama yavaş. "
                "small dengeli bir başlangıçtır.")

        # çıktı klasörü
        oc = ctk.CTkFrame(side, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        oc.grid(row=6, column=0, sticky="ew", padx=12, pady=(12, 6))
        oc.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(oc, text="Kayıt klasörü", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(row=0, column=0, sticky="w",
                                                     padx=12, pady=(10, 2))
        rr = ctk.CTkFrame(oc, fg_color="transparent")
        rr.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))
        rr.grid_columnconfigure(0, weight=1)
        ctk.CTkEntry(rr, textvariable=self.su_out).grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(rr, text="Gözat", width=60, fg_color=CARD, hover_color=HOVER,
                      command=lambda: self._browse_into(self.su_out)).grid(
            row=0, column=1, padx=(8, 0))

        # toplu işte güvenlik gecikmesi
        self._delay_card(side, self.su_delay, "process").grid(
            row=7, column=0, sticky="ew", padx=12, pady=6)

        ctk.CTkLabel(
            side, text="Her dosyanın altyazısı aynı adla kaydedilir:\n  <ad>.srt",
            text_color=MUTED, justify="left", font=ctk.CTkFont(size=11)).grid(
            row=8, column=0, sticky="w", padx=16, pady=(4, 16))

        # --- sağ ana alan ---
        main = ctk.CTkFrame(self.subs_view, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(main, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=20, pady=(18, 8))
        top.grid_columnconfigure(1, weight=1)
        su_pick = ctk.CTkButton(top, text="＋  Dosya seç", height=42, width=160,
                                fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                font=ctk.CTkFont(size=14, weight="bold"),
                                command=self._subs_pick)
        su_pick.grid(row=0, column=0, sticky="w")
        add_tip(su_pick, "Video (mp4, mkv…) veya ses (mp3, wav, 3gp…) dosyası seç. "
                         "Tekli ya da çoklu seçebilirsin.")
        self.su_count_lbl = ctk.CTkLabel(top, text="0 dosya seçili",
                                         text_color=MUTED, font=ctk.CTkFont(size=12))
        self.su_count_lbl.grid(row=0, column=1, sticky="e")

        self.su_list = ctk.CTkScrollableFrame(
            main, fg_color="transparent", label_text="Seçili dosyalar",
            label_fg_color=CARD)
        self.su_list.grid(row=1, column=0, sticky="nsew", padx=20, pady=8)
        self.su_list.grid_columnconfigure(0, weight=1)
        self.su_empty = ctk.CTkLabel(
            self.su_list,
            text="Henüz dosya yok.\nVideo veya ses — tekli ya da çoklu seçebilirsiniz.",
            text_color=MUTED, justify="center", font=ctk.CTkFont(size=13))
        self.su_empty.grid(row=0, column=0, pady=60)

        bar = ctk.CTkFrame(main, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", padx=20, pady=(8, 16))
        su_start = ctk.CTkButton(bar, text="▶  Altyazıları ayıkla", height=42,
                                 fg_color=OK, hover_color="#2fb574",
                                 text_color="#07130d",
                                 font=ctk.CTkFont(size=14, weight="bold"),
                                 command=self._subs_start)
        su_start.pack(side="left")
        add_tip(su_start, "Seçili dosyalardan altyazıyı seçilen yöntemle çıkarır "
                          "ve her birini aynı adla kaydeder.")
        su_clr = ctk.CTkButton(bar, text="Temizle", height=42, width=90, fg_color=CARD,
                               hover_color=HOVER, command=self._subs_clear)
        su_clr.pack(side="left", padx=8)
        add_tip(su_clr, "Seçili dosya listesini boşaltır.")

    def _subs_source_changed(self, _=None):
        whisper = self.su_source.get() == "Sesten çıkart"
        self.su_source_note.configure(
            text=("Sesi tanıyıp altyazı üretir (Whisper)."
                  if whisper else
                  "Videonun içindeki hazır altyazı akışını çıkarır."))
        # "önce gömülü dene" yalnızca Gömülü ayıkla modunda anlamlı
        self.su_fallback_chk.configure(state="disabled" if whisper else "normal")
        # Whisper modeli: sesten çıkartırken ya da gömülü+fallback açıkken gerekli
        need_whisper = whisper or self.su_fallback.get()
        self.su_model_menu.configure(state="normal" if need_whisper else "disabled")

    def _subs_update_sources(self):
        """Seçime göre kaynak seçeneklerini uyarlar:
        - video varsa: Gömülü ayıkla + Sesten çıkart
        - yalnızca ses varsa: sadece Sesten çıkart
        """
        has_video = any(self._F.kind(v["path"]) == "video" for v in self.su_videos)
        if has_video or not self.su_videos:
            self.su_source_seg.configure(values=["Gömülü ayıkla", "Sesten çıkart"])
        else:
            # sadece ses dosyaları -> gömülü ayıklama mümkün değil
            self.su_source_seg.configure(values=["Sesten çıkart"])
            self.su_source.set("Sesten çıkart")
        self._subs_source_changed()

    def _subs_pick(self):
        from tkinter import filedialog
        video_ext = "*.mp4 *.mkv *.webm *.mov *.avi *.flv *.m4v *.wmv *.mpg *.mpeg *.ts *.3gp"
        audio_ext = "*.mp3 *.wav *.m4a *.aac *.ogg *.opus *.flac *.3gp *.amr *.wma *.aiff *.alac"
        paths = filedialog.askopenfilenames(
            title="Video veya ses dosyası seç",
            filetypes=[("Video ve ses", video_ext + " " + audio_ext),
                       ("Video", video_ext),
                       ("Ses", audio_ext),
                       ("Tümü", "*.*")])
        for p in paths:
            if any(v["path"] == p for v in self.su_videos):
                continue
            self.su_videos.append({"path": p, "name": os.path.basename(p),
                                   "duration": self._F.probe_duration(p)})
        self._subs_rebuild()

    def _subs_add_demo(self, items):
        self.su_videos.extend(items)
        self._subs_rebuild()

    def _subs_rebuild(self):
        for w in self.su_list.winfo_children():
            if w is not self.su_empty:
                w.destroy()
        if not self.su_videos:
            self.su_empty.grid(row=0, column=0, pady=60)
        else:
            self.su_empty.grid_remove()
            for i, v in enumerate(self.su_videos):
                self._subs_video_row(i, v)
        self.su_count_lbl.configure(text=f"{len(self.su_videos)} dosya seçili")
        self._subs_update_sources()

    def _subs_video_row(self, i, v):
        f = ctk.CTkFrame(self.su_list, fg_color=CARD2, corner_radius=14,
                           border_width=1, border_color=BORDER)
        f.grid(row=i, column=0, sticky="ew", pady=5, padx=4)
        f.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(f, image=get_thumb(), text="").grid(
            row=0, column=0, rowspan=2, padx=(12, 10), pady=12)
        ctk.CTkLabel(f, text=v["name"], anchor="w",
                     font=ctk.CTkFont(size=14, weight="bold")).grid(
            row=0, column=1, sticky="ew", padx=(0, 10), pady=(12, 0))
        dur = v["duration"]
        tur = "Ses" if self._F.kind(v["path"]) == "audio" else "Video"
        parts = [tur]
        parts.append(f"Süre {self._F.mmss(dur)}" if dur > 0 else "Süre okunamadı")
        ctk.CTkLabel(f, text="  •  ".join(parts), anchor="w", text_color=MUTED,
                     font=ctk.CTkFont(size=12)).grid(
            row=1, column=1, sticky="ew", padx=(0, 10), pady=(0, 12))
        ctk.CTkButton(f, text="✕", width=30, height=30, corner_radius=8,
                      fg_color=CARD, hover_color=CARD, text_color=MUTED,
                      command=lambda p=v["path"]: self._subs_remove(p)).grid(
            row=0, column=2, rowspan=2, padx=(0, 12))

    def _subs_remove(self, path):
        self.su_videos = [v for v in self.su_videos if v["path"] != path]
        self._subs_rebuild()

    def _subs_start(self):
        if not self.su_videos:
            self._toast_subs("Önce dosya seçin")
            return
        self._toast_subs("Altyazı motoru eklenince çalışacak (şimdilik arayüz)")

    def _subs_clear(self):
        self.su_videos.clear()
        self._subs_rebuild()

    def _toast_subs(self, msg):
        self.su_count_lbl.configure(text=msg, text_color=WARN)
        self.after(2400, lambda: self.su_count_lbl.configure(
            text_color=MUTED, text=f"{len(self.su_videos)} dosya seçili"))

    def _browse_into(self, var):
        from tkinter import filedialog
        d = filedialog.askdirectory(initialdir=var.get())
        if d:
            var.set(d)

    def _mode_changed(self, val):
        if val == "Toplu":
            self.single_entry.grid_remove()
            self.batch_box.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 4))
            self.add_btn.configure(text="＋  Hepsini ekle")
            self.pl_btn.grid(row=1, column=0, columnspan=2, sticky="w",
                             padx=14, pady=(0, 12))
        else:
            self.batch_box.grid_remove()
            self.pl_btn.grid_remove()
            self.single_entry.grid(row=0, column=0, sticky="ew", padx=14, pady=14)
            self.add_btn.configure(text="＋  Kuyruğa ekle")

    # ----- eylemler --------------------------------------------------
    def _current_steps(self) -> list[Step]:
        steps = []
        if self.v_video.get():
            steps.append(Step.VIDEO)
        if self.v_audio.get():
            steps.append(Step.AUDIO)
        if self.v_subs.get():
            steps.append(Step.SUBS)
        if self.v_trans.get():
            steps.append(Step.TRANSCRIBE)
        return steps

    def _add(self):
        steps = self._current_steps()
        if not steps:
            self._toast("En az bir indirme tipi seçin")
            return

        urls: list[str] = []
        if self.mode.get() == "Toplu":
            raw = self.batch_box.get("1.0", "end").strip()
            urls = [u.strip() for u in raw.splitlines() if u.strip()]
        else:
            u = self.single_entry.get().strip()
            if u:
                urls = [u]

        if not urls:
            self._toast("Önce bir bağlantı girin")
            return

        for u in urls:
            task = Task(url=u, steps=list(steps))
            row = TaskRow(self.list, task, on_action=self._row_action)
            self.rows[task.id] = row
            self._relayout_rows()

        self.single_entry.delete(0, "end")
        self.batch_box.delete("1.0", "end")
        self._update_counter()

    def _open_playlist(self):
        steps = self._current_steps()
        if not steps:
            self._toast("En az bir indirme tipi seçin")
            return
        # sahte playlist verisi (gerçek motor eklenince yt-dlp'den gelecek)
        fake = [
            {"title": "First Steps - Blender 2.80 Fundamentals", "uploader": "Blender", "dur": "00:59"},
            {"title": "Viewport Navigation - Blender 2.80", "uploader": "Blender", "dur": "03:42"},
            {"title": "Interface Overview - Blender 2.80", "uploader": "Blender", "dur": "11:13"},
            {"title": "Select & Transform - Blender 2.80", "uploader": "Blender", "dur": "11:06"},
            {"title": "Add & Delete - Blender 2.80", "uploader": "Blender", "dur": "06:04"},
        ]

        def on_confirm(chosen):
            for it in chosen:
                task = Task(url="https://youtu.be/" + it["title"][:6], steps=list(steps))
                from core.models import VideoInfo
                task.info = VideoInfo(url=task.url, title=it["title"],
                                      uploader=it["uploader"])
                row = TaskRow(self.list, task, on_action=self._row_action)
                self.rows[task.id] = row
            self._relayout_rows()
            self._update_counter()
            self._toast(f"{len(chosen)} video kuyruğa eklendi")

        PlaylistDialog(self, "Blender Fundamentals 2.8", fake, on_confirm)

    def _row_action(self, task: Task, action: str):
        if action == "cancel":
            task.status = Status.CANCELLED
            row = self.rows.get(task.id)
            if row:
                row.refresh()
            self._toast("İndirme iptal edildi")
        elif action == "open":
            self._toast("Klasörü aç (motor eklenince çalışacak)")
        elif action == "play":
            self._toast("Oynat (motor eklenince çalışacak)")

    def _relayout_rows(self):
        self.empty.grid_remove()
        for i, row in enumerate(self.rows.values()):
            row.grid(row=i, column=0, sticky="ew", pady=5, padx=4)
            row.refresh()

    def _start_all(self):
        pending = [r.task for r in self.rows.values()
                   if r.task.status == Status.QUEUED]
        if not pending:
            self._toast("Kuyrukta bekleyen video yok")
            return
        for t in pending:
            self.engine.submit(t)

    def _clear(self):
        done = [tid for tid, r in self.rows.items()
                if r.task.status in (Status.DONE, Status.CANCELLED, Status.ERROR)]
        for tid in done:
            self.rows[tid].destroy()
            del self.rows[tid]
        if not self.rows:
            self.empty.grid(row=0, column=0, pady=60)
        else:
            self._relayout_rows()
        self._update_counter()

    def _browse(self):
        from tkinter import filedialog
        d = filedialog.askdirectory(initialdir=self.out_dir.get())
        if d:
            self.out_dir.set(d)

    def _update_counter(self):
        n = len(self.rows)
        self.counter.configure(text=f"{n} video kuyrukta")

    def _toast(self, msg: str):
        self.counter.configure(text=msg, text_color=WARN)
        self.after(2200, lambda: self.counter.configure(
            text_color=MUTED) or self._update_counter())

    # ----- motordan gelen güncellemeler -----------------------------
    def _drain_queue(self):
        try:
            while True:
                task = self.q.get_nowait()
                row = self.rows.get(task.id)
                if row:
                    row.refresh()
        except queue.Empty:
            pass
        self.after(60, self._drain_queue)

    def _on_close(self):
        self.engine.shutdown()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
