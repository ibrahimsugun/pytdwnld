# Media Downloader

Video indirme, kare çıkarma ve altyazı ayıklama için modern, koyu temalı bir
masaüstü aracı. **v2** ile proje, komut satırı (CLI) indiricisinden
CustomTkinter tabanlı grafik arayüze taşındı.

> **Not:** Şu an **arayüz (v2) tamamlanmış durumda**; indirme/işleme motorları
> (yt-dlp, ffmpeg, Whisper) henüz bağlı değildir — düğmeler ve ilerleme
> göstergeleri simülasyonla çalışır. Arayüz, motorlar aynı yapıya takılacak
> şekilde tasarlandı.

---

## Görünümler

Uygulama üstteki sekmelerden üç çalışma alanı sunar:

| Görünüm | Ne işe yarar |
|---|---|
| **İndirici** | YouTube / Instagram / TikTok bağlantısından video, ses, altyazı ve transkript indirir. Tekli ve toplu (playlist dâhil). |
| **Video Parçalama** | Bir videoyu belirli aralıklarla kare (ekran görüntüsü) görsellerine böler — yapay zekâ ile görsel analiz için ideal. |
| **Altyazı Ayıkla** | Video veya ses dosyasından altyazı çıkarır: gömülü altyazıyı ayıklar ya da sesten (Whisper) üretir. |

### İndirici
![İndirici](docs/screenshots/v2-downloader.png)

### Video Parçalama
![Video Parçalama](docs/screenshots/v2-frames.png)

### Altyazı Ayıkla
![Altyazı Ayıkla](docs/screenshots/v2-subtitles.png)

---

## Arayüz rehberi (her öğe ne yapar)

Her kontrolün üzerine gelince kısa bir **tooltip** (açıklama balonu) çıkar.
Aşağıda tüm öğelerin özeti var.

### Üst çubuk
- **İndirici / Video Parçalama / Altyazı Ayıkla** — çalışma alanları arası geçiş.
- **vX.X** — sürüm bilgisi.

### İndirici görünümü
**Sol panel — İndirme seçenekleri** (her biri açılıp kapanan tik):
- **Video** — görüntü + sesi birlikte indirir. Alt ayarlar: **Kalite** (En iyi / 1080p / 720p / 480p) ve **Format** (mp4 / mkv / webm).
- **Ses** — yalnızca ses parçasını ayıklar. **Format** (mp3 / m4a / wav / opus) ve **Bit hızı** (128–320 kbps).
- **Altyazı** — varsa hazır altyazıyı indirir. **Dil** ve **Biçim** (srt / vtt / ass).
- **Transkript** — sesi metne çevirip `.txt` kaydeder (Whisper). **Model** ve **Dil**.
- **Kayıt klasörü** — indirilenlerin kök klasörü. Her video ayrı klasöre iner; video, ses ve transkript aynı adı taşır.

**Sağ panel:**
- **Platform sekmeleri** (YouTube / Instagram / TikTok) — kaynağı seçer; vurgu rengi ve ipucu metni ona göre değişir. *(Şimdilik görsel.)*
- **Tekli / Toplu** — Tekli: tek bağlantı. Toplu: her satıra bir bağlantı.
- **Kuyruğa ekle** — seçili indirme tipleriyle bağlantıyı kuyruğa ekler.
- **Playlist'ten seç…** (Toplu modda) — playlist içindeki videoları listeleyip tek tek seçtirir.
- **İndirme kuyruğu** — her satırda: küçük önizleme, başlık, adım rozetleri (Video/Ses/Altyazı/Transkript), ilerleme çubuğu + yüzde, hız ve kalan süre. Satır aksiyonları: indirilirken **✕ iptal**, bitince **📂 klasörü aç** ve **▶ oynat**.
- **Tümünü indir** — bekleyen tüm satırları başlatır. **Temizle** — biten/iptal satırları kaldırır.

### Video Parçalama görünümü
**Sol panel — Çıktı ayarları:**
- **Görsel formatı** — PNG (kayıpsız) / JPG / WEBP (yapay zekâ için kompakt).
- **Çıktı boyutu** — en uzun kenara göre küçültme (Orijinal, 1920, 1280, 1024, 768, 512 px).
- **Sıklık** — 1–30 sn arası sürüklenebilir kaydırıcı: kaç saniyede bir kare alınacağı.
- **Kayıt klasörü** — kareler buraya iner.

**Sağ panel:**
- **Video seç** — bilgisayardan tekli/çoklu video seçimi.
- **Tahmin bandı** — işlem başlamadan, mevcut ayarlarla oluşacak **toplam kare sayısı** ve **yaklaşık klasör boyutu**. Ayarlar değiştikçe anında güncellenir.
- **Seçili videolar** — her satırda önizleme, dosya adı, **dk:sn süre** ve o videodan çıkacak kare sayısı.
- **Kareleri çıkar** — her videoyu kendi klasörüne böler.

**AI-dostu çıktı:** her video `<ad>_frames/` klasörüne iner; kareler
`frame_0001_t0m05s.<format>` düzeniyle adlandırılır; ayrıca zaman damgalarını
içeren bir `frames.json` yazılır.

### Altyazı Ayıkla görünümü
**Sol panel — Altyazı ayarları:**
- **Kaynak** — **Gömülü ayıkla** (dosyadaki hazır altyazıyı çıkarır; yalnızca video) veya **Sesten çıkart** (konuşmayı tanıyıp üretir — Whisper).
- **Önce gömülü dene, yoksa sesten çıkart** — video için akıllı geri dönüş: gömülü altyazı yoksa otomatik Whisper'a geçer.
- **Altyazı formatı** — srt / vtt (zaman kodlu) veya txt (düz metin).
- **Dil** ve **Whisper modeli** (sesten üretimde).
- **Kayıt klasörü.**

**Sağ panel:**
- **Dosya seç** — video (mp4, mkv, webm, mov…) veya ses (mp3, wav, m4a, aac, ogg, opus, flac, 3gp…) dosyası; tekli/çoklu.
- **Seçili dosyalar** — her satırda önizleme, dosya türü (Video/Ses) ve süre. Yalnızca ses seçiliyse "Gömülü ayıkla" otomatik gizlenir.
- **Altyazıları ayıkla** — her dosyanın altyazısını aynı adla kaydeder.

---

## Kurulum

```bash
pip install -r requirements-ui.txt
```

Gerçek indirme/işleme motorları bağlandığında ayrıca gerekecek:
[yt-dlp](https://github.com/yt-dlp/yt-dlp), [FFmpeg](https://ffmpeg.org/) ve
(transkript/altyazı üretimi için) Whisper.

## Çalıştırma

```bash
python app.py
```

## Proje yapısı

```
app.py              # v2 grafik arayüz (3 görünüm)
core/
  models.py         # ortak veri modelleri (Task, Step, DownloadOptions…)
  engine.py         # indirme motoru (şimdilik simülasyon)
  frames.py         # kare-çıkarma tahmini, süre okuma, AI-dostu isimlendirme
  assets.py         # placeholder önizmel görseli
  tooltip.py        # tooltip bileşeni
requirements-ui.txt # arayüz bağımlılıkları (customtkinter, pillow)
main.py             # v1 komut satırı indiricisi (eski sürüm, korunuyor)
```

## Sürümler

- **v2** — CustomTkinter grafik arayüz; indirme + video parçalama + altyazı ayıklama görünümleri. *(Arayüz hazır, motorlar bağlanıyor.)*
- **v1** — `main.py` içindeki komut satırı YouTube indiricisi.

## Yol haritası

- [ ] yt-dlp indirme motorunu arayüze bağlamak
- [ ] ffmpeg ile kare çıkarma
- [ ] gömülü altyazı ayıklama + Whisper ile sesten üretim
- [ ] gerçek thumbnail ve video süreleri
- [ ] Instagram / TikTok kaynaklarını etkinleştirmek
