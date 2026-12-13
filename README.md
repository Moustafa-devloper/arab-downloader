<div align="center">

<img src="assets/banner.png" alt="نزّلها — arab-downloader" width="100%">

# 🎬 نزّلها — arab-downloader

### أداة تحميل فيديو بواجهة عربية كاملة — نواة Rust خفيفة + تطبيق سطح مكتب Python

**الصق الرابط، اختر الجودة، نزّل. بلا تعقيد، وبالعربي من الأول للآخر.**

*Arabic-first video downloader — a featherweight Rust core + Python desktop app, powered by yt-dlp*

[![CI](https://github.com/Moustafa-devloper/arab-downloader/actions/workflows/ci.yml/badge.svg)](https://github.com/Moustafa-devloper/arab-downloader/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)
[![Rust](https://img.shields.io/badge/Rust-1.70%2B-dea584.svg?logo=rust)](https://www.rust-lang.org)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg?logo=python&logoColor=white)](https://www.python.org)
[![yt-dlp](https://img.shields.io/badge/engine-yt--dlp-red.svg)](https://github.com/yt-dlp/yt-dlp)
[![Platform](https://img.shields.io/badge/Windows%20%7C%20Linux%20%7C%20macOS-supported-blue.svg)](#-التثبيت)
[![Stars](https://img.shields.io/github/stars/Moustafa-devloper/arab-downloader?style=social)](https://github.com/Moustafa-devloper/arab-downloader/stargazers)

[🚀 التثبيت](#-التثبيت) •
[📖 الاستعمال](#-الاستعمال) •
[✨ المميزات](#-المميزات) •
[🖥️ الواجهة](#️-الواجهة-الرسومية) •
[🇬🇧 English](#-english)

</div>

---

## ✨ المميزات

| | |
|---|---|
| 🌍 **عربي أولًا** | واجهة عربية/إنجليزية بتبديل فوري في التطبيق (RTL/LTR، تُحفظ اللغة) و`--lang en` في الطرفية |
| ⚡ **نواة Rust** | صفر مكتبات خارجية — بيناري واحد ~400KB، يبني حتى بلا إنترنت ويبدأ فورًا |
| 🎞️ **كل الجودات** | `best` / 1080 / 720 / 480 / 360، أو صوت **MP3** فقط |
| 📝 **ترجمة مصاحبة** | عربية أو إنجليزية بصيغة SRT جاهزة للمشغلات |
| 📃 **قوائم وجماعي** | قوائم تشغيل كاملة + تحميل روابط كثيرة من ملف نصي |
| 🖥️ **تطبيق سطح مكتب** | واجهة Python داكنة بأيقونات، سجل مباشر، واختيار مجلد |
| 🖼️ **بيانات غنية** | صورة مصغرة وبيانات وصفية مضمّنة في الملف |
| 🔌 **قوة yt-dlp كاملة** | مرّر أي خيار إضافي بعد `--` وسيصل للمحرك كما هو |
| 🔒 **آمن بالتصميم** | تحقق من الروابط (http/https فقط) وتشغيل بلا shell |

> ⚖️ **ملاحظة قانونية:** حمّل فقط المحتوى الذي تملكه أو لك حق حفظه.
> الأداة لا تتجاوز DRM ولا الجدران المدفوعة؛ تجلب البث النظيف الذي
> يقدمه المصدر نفسه — بلا علامة مائية عندما توفر المنصة ذلك.

## 🚀 التثبيت

**المتطلبات:** [yt-dlp](https://github.com/yt-dlp/yt-dlp) + [ffmpeg](https://ffmpeg.org) (للدمج واستخراج الصوت)

```bash
# 1) محرك التحميل
pip install -U yt-dlp

# 2) المشروع
git clone https://github.com/Moustafa-devloper/arab-downloader.git
cd arab-downloader

# 3) بناء نواة Rust
cargo build --release        # البيناري: target/release/arab-dl
```

لا تريد Rust؟ الواجهة الرسومية تشتغل وحدها مع yt-dlp مباشرة:

```bash
python3 python/arab_downloader.py
```

## 📖 الاستعمال

```bash
arab-dl https://youtu.be/VIDEO            # أفضل جودة متاحة
arab-dl -q 720 -o ~/Videos <رابط>          # 720p في مجلد محدد
arab-dl -q 1080 <رابط>                     # Full HD
arab-dl -a <رابط>                          # صوت MP3 فقط 🎵
arab-dl --subs ar <رابط>                   # فيديو + ترجمة عربية
arab-dl --subs en <رابط>                   # فيديو + ترجمة إنجليزية
arab-dl -p <رابط-قائمة>                    # قائمة تشغيل كاملة
arab-dl -b links.txt                       # روابط من ملف (سطر لكل رابط)
arab-dl -i <رابط>                          # معلومات الفيديو فقط، بلا تحميل
arab-dl --lang en -q 720 <url>             # English interface
arab-dl <رابط> -- --write-thumbnail        # أي خيار yt-dlp إضافي
```

### 🖥️ الواجهة الرسومية

```bash
python3 python/arab_downloader.py          # التطبيق (زر العربية/English في الأعلى)
python3 python/arab_downloader.py --lang en  # English GUI
python3 python/arab_downloader.py -q 480 <رابط>   # أو من الطرفية عبر Python
```

<div align="center">
<img src="docs/screenshot.png" alt="واجهة نزّلها الداكنة بالعربية" width="720">
<br>
<sub>الواجهة الداكنة v0.3: عربي RTL / English LTR بتبديل فوري</sub>
<br><img src="docs/screenshot-en.png" alt="English GUI" width="720">
</div>

## 🏗️ البنية

```
arab-downloader/
├── src/main.rs               # ⚡ نواة Rust — CLI عربي، تحقق، بناء أوامر yt-dlp
├── python/arab_downloader.py # 🖥️ تطبيق سطح مكتب + CLI (يستعمل النواة أو yt-dlp)
├── assets/                   # 🎨 الشعار، البانر والأيقونات (أصلية، مولّدة بالكود)
├── tools/                    # 🛠️ توليد الأصول ولقطة الشاشة
├── docs/screenshot.png       # 📸 لقطة الواجهة
├── LEARNING.md               # 📚 ما قرأناه من 20 مرجع Rust/Python
├── CONTRIBUTING.md           # 🤝 دليل المساهمة
└── .github/workflows/ci.yml  # ✅ cargo test + Python smoke test
```

## 🧪 الاختبار

```bash
cargo test        # 7 اختبارات وحدة: روابط، جودات، تمرير خيارات…
```

تم التحقق حيًّا: تحميل فيديو CC0 مباشر وفيديو من Wikimedia Commons
عبر النواة، والملفات سليمة بـ ffprobe (H.264/VP9 + صوت).

## 🗺️ خارطة الطريق

- [ ] إصدارات جاهزة (Releases) ببيناريات Windows/Linux
- [x] لقطة شاشة الواجهة
- [ ] فيديو تعريفي
- [ ] دعم السحب والإفلات في الواجهة
- [ ] قائمة تحميلات متعددة بالتوازي

## 🤝 المساهمة

أهلًا بالمساهمات! اقرأ [CONTRIBUTING.md](CONTRIBUTING.md)، افتح Issue
للأفكار والأخطاء، وPull Request للتحسينات. إذا عجبتك الأداة،
⭐ **نجمة على GitHub** تساعدها توصل لناس أكثر.

---

## 🇬🇧 English

<div align="center">

**arab-downloader** is an Arabic-first video downloader:
a zero-dependency **Rust CLI** (`arab-dl`, ~400KB single binary)
plus a **Python desktop GUI**, both driving [yt-dlp](https://github.com/yt-dlp/yt-dlp).

</div>

**Features:** quality presets (`best`/1080/720/480/360), MP3 audio
extraction, Arabic/English subtitles (SRT), playlists, batch files,
thumbnails, embedded metadata, dark bilingual GUI (instant Arabic/English toggle, RTL/LTR mirroring, persisted language) with icons and a live log,
URL validation, shell-free execution, and full yt-dlp option
passthrough after `--`.

```bash
pip install -U yt-dlp                 # engine (+ ffmpeg for merging/audio)
git clone https://github.com/Moustafa-devloper/arab-downloader.git
cd arab-downloader
cargo build --release                 # target/release/arab-dl

./target/release/arab-dl --lang en -q 720 <url>
./target/release/arab-dl -a <url>     # MP3 only
python3 python/arab_downloader.py     # desktop GUI (Arabic/English toggle)
python3 python/arab_downloader.py --lang en  # English GUI
cargo test                            # 7 unit tests
```

**Legal note:** download only content you own or have the right to
save. No DRM or paywall bypass — the tool fetches the clean stream
the source itself provides (watermark-free where the platform offers it).

## 📄 License

[MIT](LICENSE) © [Moustafa-devloper](https://github.com/Moustafa-devloper) —
yt-dlp is a separate project under its own license.

<div align="center">
<sub>صُنع بـ ❤️ وRust — إذا نفعاتك الأداة، خلّي ⭐</sub>
</div>
