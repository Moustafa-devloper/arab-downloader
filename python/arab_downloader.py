#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
نزّلها — arab-downloader (Python wrapper) v0.3.0

واجهة رسومية داكنة عربية/إنجليزية بتبديل فوري (tkinter) + سطر أوامر،
فوق نواة Rust `arab-dl` إن وُجدت، وإلا مباشرة فوق yt-dlp.

Bilingual Arabic/English dark GUI with instant language toggle (tkinter)
+ CLI, on top of the Rust `arab-dl` core when available, otherwise
directly on yt-dlp. Language choice is persisted; layout mirrors
RTL (Arabic) / LTR (English) without restart.

Legal use only: download content you own or have the right to save.
No DRM / paywall bypass.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
from pathlib import Path

VERSION = "0.3.0"
QUALITIES = ["best", "1080", "720", "480", "360"]
LANGS = ("ar", "en")

# ------------------------------------------------------------------- i18n --
STRINGS: dict[str, dict[str, str]] = {
    "ar": {
        "app_name": "نزّلها",
        "tagline": "أداة تحميل فيديو — بالعربي والإنجليزية",
        "url_label": "رابط الفيديو",
        "url_hint": "الصق رابط يوتيوب أو تيك توك أو أي منصة",
        "paste": "لصق",
        "quality": "الجودة",
        "audio": "صوت MP3",
        "subs": "ترجمة AR+EN",
        "playlist": "قائمة كاملة",
        "folder": "مجلد الحفظ",
        "browse": "اختر",
        "download": "حمّل الآن",
        "downloading": "جارٍ التحميل…",
        "ready": "جاهز",
        "started": "بدأ التحميل…",
        "done": "كمل بنجاح ✓",
        "failed": "فشل التحميل",
        "error": "خطأ",
        "bad_url": "أدخل رابطًا صحيحًا يبدأ بـ http",
        "no_ytdlp": "yt-dlp غير مثبت — ثبّته: pip install -U yt-dlp",
        "legal": "حمّل فقط المحتوى الذي تملكه أو لك حق حفظه.",
        "log": "السجل",
        "engine_rust": "نواة راست",
        "engine_ytdlp": "yt-dlp مباشرة",
    },
    "en": {
        "app_name": "Nazzilha",
        "tagline": "Video downloader — Arabic & English",
        "url_label": "Video URL",
        "url_hint": "Paste a YouTube, TikTok, or any yt-dlp-supported link",
        "paste": "Paste",
        "quality": "Quality",
        "audio": "MP3 audio",
        "subs": "Subtitles AR+EN",
        "playlist": "Full playlist",
        "folder": "Save folder",
        "browse": "Browse",
        "download": "Download now",
        "downloading": "Downloading…",
        "ready": "Ready",
        "started": "Download started…",
        "done": "Done ✓",
        "failed": "Download failed",
        "error": "Error",
        "bad_url": "Enter a valid URL starting with http",
        "no_ytdlp": "yt-dlp is not installed — run: pip install -U yt-dlp",
        "legal": "Only download content you own or have the right to save.",
        "log": "Log",
        "engine_rust": "Engine: Rust core",
        "engine_ytdlp": "Engine: yt-dlp direct",
    },
}


def tr(lang: str, key: str) -> str:
    """Translate `key`; fall back to English, then the key itself."""
    return STRINGS.get(lang, {}).get(key) or STRINGS["en"].get(key) or key


def config_path() -> Path:
    if sys.platform.startswith("win"):
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME",
                                   Path.home() / ".config"))
    return base / "arab-downloader" / "settings.json"


def load_lang() -> str:
    try:
        data = json.loads(config_path().read_text(encoding="utf-8"))
        if data.get("lang") in LANGS:
            return data["lang"]
    except (OSError, ValueError):
        pass
    return "ar"


def save_lang(lang: str) -> None:
    try:
        path = config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"lang": lang}), encoding="utf-8")
    except OSError:
        pass


# ------------------------------------------------------------------ core --
def find_rust_core() -> str | None:
    """Locate the arab-dl binary: PATH, repo target/, or next to this file."""
    found = shutil.which("arab-dl")
    if found:
        return found
    here = Path(__file__).resolve().parent
    for cand in (
        here.parent / "target" / "release" / "arab-dl",
        here.parent / "target" / "debug" / "arab-dl",
        here / "arab-dl",
    ):
        if cand.is_file():
            return str(cand)
    return None


def ytdlp_cmd() -> list[str] | None:
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    # project venv (used by the live test / portable installs)
    here = Path(__file__).resolve().parent
    for cand in (here.parent / ".venv" / "bin" / "yt-dlp",
                 here.parent / ".venv" / "Scripts" / "yt-dlp.exe"):
        if cand.is_file():
            return [str(cand)]
    try:
        import yt_dlp  # noqa: F401
        return [sys.executable, "-m", "yt_dlp"]
    except ImportError:
        return None


def build_command(url: str, quality: str = "best", audio: bool = False,
                  output: str = ".", subs: str | None = None,
                  playlist: bool = False, lang: str = "ar") -> list[str]:
    """Prefer the Rust core; fall back to yt-dlp with the same semantics."""
    core = find_rust_core()
    if core:
        cmd = [core, "--lang", lang if lang in LANGS else "ar",
               "-q", quality, "-o", output]
        if audio:
            cmd.append("-a")
        if playlist:
            cmd.append("-p")
        if subs:
            cmd += ["--subs", subs]
        cmd.append(url)
        return cmd
    base = ytdlp_cmd()
    if base is None:
        raise RuntimeError(tr(lang, "no_ytdlp"))
    cmd = base + ["--no-warnings", "--restrict-filenames", "--progress"]
    if not playlist:
        cmd.append("--no-playlist")
    if audio:
        cmd += ["-x", "--audio-format", "mp3", "--audio-quality", "0",
                "-f", "bestaudio/best"]
    else:
        sel = ("bestvideo+bestaudio/best" if quality == "best" else
               f"bestvideo[height<={quality}]+bestaudio/best[height<={quality}]/best")
        cmd += ["-f", sel, "--merge-output-format", "mp4"]
    template = str(Path(output) / "%(title).120B [%(id)s].%(ext)s")
    cmd += ["-o", template, "--embed-metadata"]
    if subs:
        cmd += ["--write-subs", "--write-auto-subs", "--sub-langs", subs,
                "--convert-subs", "srt"]
    cmd.append(url)
    return cmd


def download(url: str, **kw) -> int:
    cmd = build_command(url, **kw)
    print("🎬", " ".join(cmd))
    return subprocess.call(cmd)


_PROGRESS_RE = re.compile(
    r"\[download\]\s+(?P<pct>[\d.]+)%"
    r"(?:.*?at\s+(?P<speed>\S+))?(?:.*?ETA\s+(?P<eta>\S+))?")


def parse_progress(line: str) -> tuple[float, str, str] | None:
    """Parse a yt-dlp progress line -> (percent, speed, eta) or None."""
    m = _PROGRESS_RE.search(line)
    if not m:
        return None
    return float(m["pct"]), m["speed"] or "", m["eta"] or ""


# ------------------------------------------------- Arabic display (Linux) --
# Tk on X11 neither shapes nor bidi-reorders Arabic, so on Linux we convert
# logical Arabic to shaped presentation forms in visual order ourselves.
# Windows/macOS Tk handles RTL natively and gets the raw string.
_FORMS: dict[str, dict[str, str]] = {}
for _cp in range(0xFE80, 0x10000):
    _dec = unicodedata.decomposition(chr(_cp))
    _parts = _dec.split()
    if len(_parts) == 2 and _parts[0] in (
            "<isolated>", "<final>", "<initial>", "<medial>"):
        _FORMS.setdefault(chr(int(_parts[1], 16)), {})[_parts[0][1:-1]] = chr(_cp)
_RIGHT_JOIN = set("اأإآدذرزؤةىو")   # join to the previous letter only
_NON_JOIN = set("ء")
_AR_RUN = re.compile(r"[؀-ۿݐ-ݿ]+|[^؀-ۿݐ-ݿ]+")
_MIRROR = str.maketrans("()[]{}", ")(][}{")


def _shape(word: str) -> str:
    out = []
    for i, ch in enumerate(word):
        if ch not in _FORMS:
            out.append(ch)
            continue
        prev = word[i - 1] if i else ""
        nxt = word[i + 1] if i + 1 < len(word) else ""
        join_prev = (prev in _FORMS and prev not in _RIGHT_JOIN
                     and prev not in _NON_JOIN)
        join_next = (ch not in _RIGHT_JOIN and ch not in _NON_JOIN
                     and nxt in _FORMS)
        form = ("medial" if join_prev and join_next else
                "final" if join_prev else
                "initial" if join_next else "isolated")
        out.append(_FORMS[ch].get(form, _FORMS[ch].get("isolated", ch)))
    return "".join(out)


def ar(text: str) -> str:
    """Arabic string ready for display in this platform's Tk."""
    if not sys.platform.startswith("linux"):
        return text
    out = []
    for run in reversed(_AR_RUN.findall(text)):
        if run and "؀" <= run[0] <= "ۿ":
            out.append(_shape(run)[::-1])
        else:
            out.append(run.translate(_MIRROR))
    return "".join(out)


# ------------------------------------------------------------------ theme --
# Design tokens (Claude plan): deep dark surfaces, violet primary, mint ok.
THEME = {
    "bg": "#0E1014", "panel": "#161920", "panel2": "#1E222C",
    "border": "#2A2F3D", "accent": "#7C5CFF", "accent_hi": "#9D85FF",
    "accent_dark": "#5F43D6", "mint": "#2DD4BF", "text": "#F2F4FA",
    "muted": "#9AA3B8", "danger": "#F87171", "ok": "#34D399",
    "entry": "#10131A",
}


def assets_dir() -> Path | None:
    here = Path(__file__).resolve().parent
    for cand in (here.parent / "assets", here / "assets"):
        if cand.is_dir():
            return cand
    return None


# -------------------------------------------------------------------- GUI --
def build_gui(root, lang: str | None = None, state: dict | None = None):
    """Build the whole window on `root`; returns a dict of key widgets.

    `lang` is "ar" (RTL) or "en" (LTR); None loads the persisted choice.
    `state` carries field values across an instant language rebuild.
    Split from run_gui() so tools/make_screenshot.py can render demo states.
    """
    import tkinter as tk
    from tkinter import filedialog, font as tkfont, messagebox, ttk

    lang = lang if lang in LANGS else load_lang()
    state = state or {}
    rtl = lang == "ar"
    START, END = ("right", "left") if rtl else ("left", "right")
    ANCHOR = "e" if rtl else "w"

    def t(key: str) -> str:
        text = tr(lang, key)
        return ar(text) if rtl else text

    T = THEME
    # cancel a previous build's poll loop (language rebuild)
    poll_id = getattr(root, "_arab_dl_poll", None)
    if poll_id:
        try:
            root.after_cancel(poll_id)
        except Exception:
            pass
    for child in root.winfo_children():
        child.destroy()

    root.title(t("app_name") + "  |  arab-downloader")
    root.geometry("820x760")
    root.minsize(660, 640)
    root.configure(bg=T["bg"])

    families = set(tkfont.families(root))
    fam = next((f for f in ("Noto Kufi Arabic", "Cairo", "Segoe UI",
                            "Tahoma", "DejaVu Sans") if f in families),
               "TkDefaultFont")
    F = lambda size, bold=False: (fam, size, "bold" if bold else "normal")

    images: dict[str, tk.PhotoImage] = {}
    adir = assets_dir()
    if adir:
        def load(name, path, subsample=1):
            try:
                img = tk.PhotoImage(file=str(path))
                images[name] = img.subsample(subsample) if subsample > 1 else img
            except tk.TclError:
                pass
        load("logo", adir / "logo-64.png")
        load("winicon", adir / "logo-128.png")
        for name in ("link", "folder", "music", "captions", "playlist",
                     "film", "paste", "open", "clear", "spark"):
            load(name, adir / "icons" / f"{name}.png", subsample=2)
        load("download", adir / "icons" / "download-white.png", subsample=2)
        if "winicon" in images:
            root.iconphoto(True, images["winicon"])
    root._arab_dl_images = images  # keep refs alive across rebuilds

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Dark.TCombobox", fieldbackground=T["entry"],
                    background=T["panel2"], foreground=T["text"],
                    arrowcolor=T["accent_hi"], bordercolor=T["border"],
                    lightcolor=T["border"], darkcolor=T["border"], padding=6)
    style.map("Dark.TCombobox",
              fieldbackground=[("readonly", T["entry"])],
              foreground=[("readonly", T["text"])])
    style.configure("Dark.Horizontal.TProgressbar", troughcolor=T["entry"],
                    background=T["accent"], bordercolor=T["border"],
                    lightcolor=T["accent"], darkcolor=T["accent"],
                    thickness=10)
    root.option_add("*TCombobox*Listbox.background", T["panel2"])
    root.option_add("*TCombobox*Listbox.foreground", T["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", T["accent_dark"])

    def label(parent, key, size=11, color=None, bold=False, raw=False, **kw):
        return tk.Label(parent, text=key if raw else t(key),
                        bg=kw.pop("bg", parent["bg"]),
                        fg=color or T["text"], font=F(size, bold), **kw)

    def card(parent):
        return tk.Frame(parent, bg=T["panel"],
                        highlightbackground=T["border"],
                        highlightthickness=1, bd=0)

    def ghost_btn(parent, key="", icon=None, command=None):
        b = tk.Button(parent, text=t(key) if key else "",
                      image=images.get(icon) if icon else None,
                      compound=END if key and icon else "none",
                      bg=T["panel2"], fg=T["text"], font=F(10, bold=True),
                      activebackground=T["border"], activeforeground=T["text"],
                      relief="flat", bd=0, padx=12, pady=7, cursor="hand2",
                      command=command)
        b.bind("<Enter>", lambda _e: b.configure(bg=T["border"]))
        b.bind("<Leave>", lambda _e: b.configure(bg=T["panel2"]))
        return b

    def entry(parent, var):
        return tk.Entry(parent, textvariable=var, justify="left",
                        bg=T["entry"], fg=T["text"], font=F(11),
                        insertbackground=T["accent_hi"], relief="flat",
                        highlightbackground=T["border"],
                        highlightcolor=T["accent"], highlightthickness=1)

    # gradient accent strip (violet -> mint, stepped)
    strip = tk.Frame(root, bg=T["bg"], height=4)
    strip.pack(fill="x")
    for color in ("#7C5CFF", "#6A6BFF", "#4F86FF", "#2EA8E0", "#2DD4BF"):
        tk.Frame(strip, bg=color, height=4).pack(side="left", fill="x",
                                                 expand=True)

    outer = tk.Frame(root, bg=T["bg"])
    outer.pack(fill="both", expand=True, padx=20, pady=16)

    # --- header ---
    head = tk.Frame(outer, bg=T["bg"])
    head.pack(fill="x")
    if "logo" in images:
        tk.Label(head, image=images["logo"], bg=T["bg"]).pack(side=START)
    titles = tk.Frame(head, bg=T["bg"])
    titles.pack(side=START, padx=12)
    label(titles, "app_name", 25, bold=True).pack(anchor=ANCHOR)
    label(titles, "tagline", 11, color=T["muted"]).pack(anchor=ANCHOR)

    # language toggle (segmented) + version chip, at the end side
    toggle = tk.Frame(head, bg=T["panel2"], highlightbackground=T["border"],
                      highlightthickness=1)
    toggle.pack(side=END, anchor="n")

    def current_state():
        return {"url": url_var.get(), "quality": quality_var.get(),
                "audio": audio_var.get(), "subs": subs_var.get(),
                "playlist": playlist_var.get(), "out": out_var.get(),
                "log": log_lines}

    def set_language(new_lang: str):
        if new_lang == lang:
            return
        save_lang(new_lang)
        build_gui(root, lang=new_lang, state=current_state())

    for code, text in (("ar", "العربية"), ("en", "English")):
        active = code == lang
        tk.Button(toggle, text=ar(text) if code == "ar" else text,
                  bg=T["accent"] if active else T["panel2"],
                  fg="white" if active else T["muted"],
                  font=F(10, bold=True), relief="flat", bd=0,
                  padx=14, pady=6, cursor="hand2",
                  activebackground=T["accent_dark"],
                  activeforeground="white",
                  command=lambda c=code: set_language(c)).pack(side="left")
    chip = tk.Label(head, text=f"v{VERSION}", bg=T["panel2"],
                    fg=T["accent_hi"], font=F(10, bold=True), padx=10, pady=4)
    chip.pack(side=END, anchor="n", padx=8)

    # --- main card ---
    main = card(outer)
    main.pack(fill="x", pady=(16, 10))
    inner = tk.Frame(main, bg=T["panel"])
    inner.pack(fill="x", padx=18, pady=16)

    url_var = tk.StringVar(value=state.get("url", ""))
    row = tk.Frame(inner, bg=T["panel"])
    row.pack(fill="x")
    if "link" in images:
        tk.Label(row, image=images["link"], bg=T["panel"]).pack(side=START)
    label(row, "url_label", 12, bold=True).pack(side=START, padx=6)
    label(row, "url_hint", 9, color=T["muted"]).pack(side=END)

    row = tk.Frame(inner, bg=T["panel"])
    row.pack(fill="x", pady=(8, 14))

    def paste():
        try:
            url_var.set(root.clipboard_get().strip())
        except tk.TclError:
            pass
    ghost_btn(row, "paste", "paste", paste).pack(side=END)
    ghost_btn(row, "", "clear", lambda: url_var.set("")).pack(
        side=END, padx=(6, 6) if rtl else (6, 0))
    url_entry = entry(row, url_var)
    url_entry.pack(side=START, fill="x", expand=True,
                   padx=(8, 0) if rtl else (0, 8), ipady=8)
    url_entry.focus_set()

    # options row
    row = tk.Frame(inner, bg=T["panel"])
    row.pack(fill="x", pady=(0, 14))
    if "film" in images:
        tk.Label(row, image=images["film"], bg=T["panel"]).pack(side=START)
    label(row, "quality", 11, bold=True).pack(side=START, padx=6)
    quality_var = tk.StringVar(value=state.get("quality", "best"))
    ttk.Combobox(row, textvariable=quality_var, values=QUALITIES,
                 state="readonly", width=7, style="Dark.TCombobox",
                 font=F(11)).pack(side=START)

    def check(parent, key, var, icon):
        holder = tk.Frame(parent, bg=T["panel2"],
                          highlightbackground=T["border"],
                          highlightthickness=1)
        holder.pack(side=START, padx=(0, 10) if rtl else (10, 0))
        tk.Checkbutton(holder, text=t(key), variable=var, bg=T["panel2"],
                       fg=T["text"], font=F(11), selectcolor=T["accent"],
                       activebackground=T["panel2"],
                       activeforeground=T["text"], bd=0,
                       highlightthickness=0, cursor="hand2",
                       padx=8, pady=5).pack(side=START)
        if icon in images:
            tk.Label(holder, image=images[icon],
                     bg=T["panel2"]).pack(side=START, padx=4)
        return holder

    audio_var = tk.BooleanVar(value=state.get("audio", False))
    subs_var = tk.BooleanVar(value=state.get("subs", False))
    playlist_var = tk.BooleanVar(value=state.get("playlist", False))
    check(row, "audio", audio_var, "music")
    check(row, "subs", subs_var, "captions")
    check(row, "playlist", playlist_var, "playlist")

    # folder row
    row = tk.Frame(inner, bg=T["panel"])
    row.pack(fill="x")
    if "folder" in images:
        tk.Label(row, image=images["folder"], bg=T["panel"]).pack(side=START)
    label(row, "folder", 11, bold=True).pack(side=START, padx=6)
    out_var = tk.StringVar(
        value=state.get("out", str(Path.home() / "Downloads")))

    def browse():
        chosen = filedialog.askdirectory(initialdir=out_var.get())
        if chosen:
            out_var.set(chosen)

    def open_folder():
        opener = ("explorer" if sys.platform.startswith("win") else
                  "open" if sys.platform == "darwin" else "xdg-open")
        try:
            subprocess.Popen([opener, out_var.get()])
        except OSError:
            pass

    ghost_btn(row, "browse", None, browse).pack(side=END)
    ghost_btn(row, "", "open", open_folder).pack(side=END, padx=6)
    entry(row, out_var).pack(side=START, fill="x", expand=True,
                             padx=(8, 0) if rtl else (0, 8), ipady=6)

    # --- download button ---
    btn = tk.Button(outer, text=t("download"),
                    image=images.get("download"), compound=END,
                    bg=T["accent"], fg="white", font=F(15, bold=True),
                    activebackground=T["accent_dark"], activeforeground="white",
                    relief="flat", bd=0, pady=12, cursor="hand2")
    btn.pack(fill="x", pady=(2, 12))
    btn.bind("<Enter>", lambda _e: btn["state"] == "normal"
             and btn.configure(bg=T["accent_dark"]))
    btn.bind("<Leave>", lambda _e: btn["state"] == "normal"
             and btn.configure(bg=T["accent"]))

    # --- progress + status ---
    prog_row = tk.Frame(outer, bg=T["bg"])
    prog_row.pack(fill="x")
    status_var = tk.StringVar(value=t("ready"))
    tk.Label(prog_row, textvariable=status_var, bg=T["bg"], fg=T["muted"],
             font=F(10)).pack(side=START)
    pct_var = tk.StringVar(value="")
    tk.Label(prog_row, textvariable=pct_var, bg=T["bg"],
             fg=T["accent_hi"], font=F(11, bold=True)).pack(side=END)
    progress = ttk.Progressbar(outer, style="Dark.Horizontal.TProgressbar",
                               maximum=100, value=0)
    progress.pack(fill="x", pady=(5, 12))

    foot = tk.Frame(outer, bg=T["bg"])
    foot.pack(side="bottom", fill="x", pady=(8, 0))
    label(foot, "legal", 9, color=T["muted"]).pack(side=START)
    label(foot, "engine_rust" if find_rust_core() else "engine_ytdlp",
          9, color=T["muted"]).pack(side=END)

    # --- log card ---
    log_card = card(outer)
    log_card.pack(fill="both", expand=True)
    log_head = tk.Frame(log_card, bg=T["panel"])
    log_head.pack(fill="x", padx=12, pady=(8, 0))
    if "spark" in images:
        tk.Label(log_head, image=images["spark"],
                 bg=T["panel"]).pack(side=START)
    label(log_head, "log", 10, bold=True, color=T["muted"]).pack(
        side=START, padx=6)
    log = tk.Text(log_card, height=10, bg=T["entry"], fg=T["muted"],
                  font=("DejaVu Sans Mono", 9), relief="flat", bd=0,
                  padx=10, pady=8, state="disabled", wrap="word")
    log.pack(fill="both", expand=True, padx=1, pady=(6, 1))
    log.tag_configure("ok", foreground=T["ok"])
    log.tag_configure("err", foreground=T["danger"])
    log.tag_configure("info", foreground=T["accent_hi"])

    log_lines: list[tuple[str, str | None]] = list(state.get("log", []))

    def write(line: str, tag: str | None = None) -> None:
        log_lines.append((line, tag))
        log.configure(state="normal")
        log.insert("end", line + "\n", tag or ())
        log.see("end")
        log.configure(state="disabled")

    for line, tag in log_lines:  # restore across language rebuild
        log.configure(state="normal")
        log.insert("end", line + "\n", tag or ())
        log.configure(state="disabled")

    # --- download worker (queue -> UI thread) ---
    events: queue.Queue = queue.Queue()

    def worker() -> None:
        url = url_var.get().strip()
        if not url.startswith(("http://", "https://")):
            events.put(("error", t("bad_url")))
            return
        try:
            cmd = build_command(
                url, quality=quality_var.get(), audio=audio_var.get(),
                output=out_var.get(),
                subs="ar,en" if subs_var.get() else None,
                playlist=playlist_var.get(), lang=lang)
        except RuntimeError as e:
            events.put(("error", str(e)))
            return
        events.put(("start", ""))
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        assert proc.stdout is not None
        for line in proc.stdout:
            events.put(("line", line.rstrip()))
        events.put(("done", proc.wait()))

    def poll() -> None:
        try:
            while True:
                kind, payload = events.get_nowait()
                if kind == "start":
                    write(t("started"), "info")
                    status_var.set(t("downloading"))
                elif kind == "line":
                    parsed = parse_progress(payload)
                    if parsed:
                        pct, speed, eta = parsed
                        progress.configure(value=pct)
                        pct_var.set(f"{pct:.0f}%")
                        bits = [b for b in (speed, f"ETA {eta}" if eta else "")
                                if b]
                        status_var.set("  ".join(bits) or t("downloading"))
                    elif payload.strip():
                        write(payload)
                elif kind == "error":
                    messagebox.showerror(t("error"), payload)
                    btn.configure(state="normal", bg=T["accent"])
                    status_var.set(t("ready"))
                elif kind == "done":
                    ok = payload == 0
                    progress.configure(value=100 if ok else 0)
                    pct_var.set("100%" if ok else "")
                    status_var.set(t("done") if ok else t("failed"))
                    write(t("done") if ok else f"{t('failed')} ({payload})",
                          "ok" if ok else "err")
                    btn.configure(state="normal", bg=T["accent"])
        except queue.Empty:
            pass
        root._arab_dl_poll = root.after(80, poll)

    def start() -> None:
        btn.configure(state="disabled", bg=T["panel2"])
        progress.configure(value=0)
        pct_var.set("")
        threading.Thread(target=worker, daemon=True).start()

    btn.configure(command=start)
    root.bind("<Return>", lambda _e: btn["state"] == "normal" and start())
    root._arab_dl_poll = root.after(80, poll)

    return {"url": url_var, "quality": quality_var, "audio": audio_var,
            "subs": subs_var, "playlist": playlist_var, "out": out_var,
            "status": status_var, "pct": pct_var, "progress": progress,
            "write": write, "button": btn, "images": images,
            "lang": lang, "set_language": set_language, "t": t}


def run_gui(lang: str | None = None) -> int:
    import tkinter as tk
    root = tk.Tk()
    build_gui(root, lang=lang)
    root.mainloop()
    return 0


# -------------------------------------------------------------------- CLI --
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="arab-downloader",
        description="نزّلها — أداة تحميل فيديو بالعربية والإنجليزية "
                    "(no arguments = GUI)")
    p.add_argument("urls", nargs="*", help="روابط الفيديو / video URLs")
    p.add_argument("-q", "--quality", default="best", choices=QUALITIES)
    p.add_argument("-a", "--audio", action="store_true",
                   help="صوت فقط MP3 / MP3 audio only")
    p.add_argument("-o", "--output", default=".",
                   help="مجلد الحفظ / output folder")
    p.add_argument("-p", "--playlist", action="store_true",
                   help="قائمة كاملة / full playlist")
    p.add_argument("--subs", metavar="ar,en",
                   help="ترجمة مصاحبة / subtitles")
    p.add_argument("--lang", choices=LANGS, default=None,
                   help="لغة الواجهة ar|en (تُحفظ) / interface language")
    p.add_argument("--gui", action="store_true",
                   help="فتح الواجهة الرسومية / open the GUI")
    p.add_argument("-V", "--version", action="version",
                   version=f"arab-downloader {VERSION}")
    args = p.parse_args(argv)

    lang = args.lang or load_lang()
    if args.lang:
        save_lang(args.lang)
    if args.gui or not args.urls:
        return run_gui(lang=lang)
    failures = 0
    for url in args.urls:
        code = download(url, quality=args.quality, audio=args.audio,
                        output=args.output, subs=args.subs,
                        playlist=args.playlist, lang=lang)
        failures += code != 0
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
