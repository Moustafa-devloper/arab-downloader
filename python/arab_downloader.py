#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
نزّلها — arab-downloader (Python wrapper)

واجهة عربية رسومية داكنة (tkinter) + سطر أوامر، فوق نواة Rust `arab-dl`
إن وُجدت، وإلا مباشرة فوق yt-dlp.

Arabic dark GUI (tkinter) + CLI on top of the Rust `arab-dl` core when
available, otherwise directly on yt-dlp.

Legal use only: download content you own or have the right to save.
No DRM / paywall bypass.
"""
from __future__ import annotations

import argparse
import queue
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
from pathlib import Path

VERSION = "0.2.0"
QUALITIES = ["best", "1080", "720", "480", "360"]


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
    try:
        import yt_dlp  # noqa: F401
        return [sys.executable, "-m", "yt_dlp"]
    except ImportError:
        return None


def build_command(url: str, quality: str = "best", audio: bool = False,
                  output: str = ".", subs: str | None = None,
                  playlist: bool = False) -> list[str]:
    """Prefer the Rust core; fall back to yt-dlp with the same semantics."""
    core = find_rust_core()
    if core:
        cmd = [core, "-q", quality, "-o", output]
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
        raise RuntimeError("yt-dlp غير مثبت — ثبّته: pip install -U yt-dlp")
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
THEME = {
    "bg": "#0A0F1E", "panel": "#111A2E", "panel2": "#16223C",
    "border": "#22335C", "accent": "#0EA5C6", "accent_hi": "#22D3EE",
    "accent_dark": "#0B7E99", "mint": "#2DD4BF", "text": "#E8EEF9",
    "muted": "#8FA3C8", "danger": "#F87171", "ok": "#34D399",
    "entry": "#0D1528",
}


def assets_dir() -> Path | None:
    here = Path(__file__).resolve().parent
    for cand in (here.parent / "assets", here / "assets"):
        if cand.is_dir():
            return cand
    return None


# -------------------------------------------------------------------- GUI --
def build_gui(root):
    """Build the whole window on `root`; returns a dict of key widgets.

    Split from run_gui() so tools/make_screenshot.py can render a demo
    state and capture it.
    """
    import tkinter as tk
    from tkinter import filedialog, font as tkfont, messagebox, ttk

    T = THEME
    root.title(ar("نزّلها") + "  |  arab-downloader")
    root.geometry("780x660")
    root.minsize(640, 560)
    root.configure(bg=T["bg"])

    families = set(tkfont.families(root))
    fam = next((f for f in ("Noto Kufi Arabic", "Cairo", "Segoe UI",
                            "Tahoma", "DejaVu Sans") if f in families),
               "TkDefaultFont")
    F = lambda size, bold=False: (fam, size, "bold" if bold else "normal")

    # icons (original artwork in assets/, optional at runtime)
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
            load(name, adir / "icons" / f"{name}.png", subsample=2)  # 24px
        load("download", adir / "icons" / "download-white.png", subsample=2)
        if "winicon" in images:
            root.iconphoto(True, images["winicon"])

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Dark.TCombobox", fieldbackground=T["entry"],
                    background=T["panel2"], foreground=T["text"],
                    arrowcolor=T["accent_hi"], bordercolor=T["border"],
                    lightcolor=T["border"], darkcolor=T["border"],
                    padding=6)
    style.map("Dark.TCombobox",
              fieldbackground=[("readonly", T["entry"])],
              foreground=[("readonly", T["text"])])
    style.configure("Dark.Horizontal.TProgressbar", troughcolor=T["entry"],
                    background=T["accent_hi"], bordercolor=T["border"],
                    lightcolor=T["accent_hi"], darkcolor=T["accent_hi"],
                    thickness=10)
    root.option_add("*TCombobox*Listbox.background", T["panel2"])
    root.option_add("*TCombobox*Listbox.foreground", T["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", T["accent_dark"])

    def label(parent, text, size=11, color=None, bold=False, **kw):
        return tk.Label(parent, text=ar(text), bg=kw.pop("bg", parent["bg"]),
                        fg=color or T["text"], font=F(size, bold), **kw)

    def card(parent):
        return tk.Frame(parent, bg=T["panel"], highlightbackground=T["border"],
                        highlightthickness=1, bd=0)

    def ghost_btn(parent, text="", icon=None, command=None):
        b = tk.Button(parent, text=ar(text) if text else "",
                      image=images.get(icon) if icon else None,
                      compound="right" if text and icon else "none",
                      bg=T["panel2"], fg=T["text"], font=F(10, bold=True),
                      activebackground=T["border"], activeforeground=T["text"],
                      relief="flat", bd=0, padx=12, pady=7, cursor="hand2",
                      command=command)
        b.bind("<Enter>", lambda _e: b.configure(bg=T["border"]))
        b.bind("<Leave>", lambda _e: b.configure(bg=T["panel2"]))
        return b

    def entry(parent, var, justify="left"):
        return tk.Entry(parent, textvariable=var, justify=justify,
                        bg=T["entry"], fg=T["text"], font=F(11),
                        insertbackground=T["accent_hi"], relief="flat",
                        highlightbackground=T["border"],
                        highlightcolor=T["accent"], highlightthickness=1)

    outer = tk.Frame(root, bg=T["bg"])
    outer.pack(fill="both", expand=True, padx=18, pady=14)

    # --- header (RTL: logo + title on the right) ---
    head = tk.Frame(outer, bg=T["bg"])
    head.pack(fill="x")
    if "logo" in images:
        tk.Label(head, image=images["logo"], bg=T["bg"]).pack(side="right")
    titles = tk.Frame(head, bg=T["bg"])
    titles.pack(side="right", padx=12)
    label(titles, "نزّلها", 24, bold=True).pack(anchor="e")
    label(titles, "أداة تحميل فيديو بواجهة عربية", 11,
          color=T["muted"]).pack(anchor="e")
    chip = tk.Label(head, text=f"v{VERSION}", bg=T["panel2"],
                    fg=T["accent_hi"], font=F(10, bold=True), padx=10, pady=4)
    chip.pack(side="left", anchor="n")

    # --- main card ---
    main = card(outer)
    main.pack(fill="x", pady=(14, 10))
    inner = tk.Frame(main, bg=T["panel"])
    inner.pack(fill="x", padx=16, pady=14)

    url_var = tk.StringVar()
    row = tk.Frame(inner, bg=T["panel"])
    row.pack(fill="x")
    if "link" in images:
        tk.Label(row, image=images["link"], bg=T["panel"]).pack(side="right")
    label(row, "رابط الفيديو", 12, bold=True).pack(side="right", padx=6)

    row = tk.Frame(inner, bg=T["panel"])
    row.pack(fill="x", pady=(6, 12))

    def paste():
        try:
            url_var.set(root.clipboard_get().strip())
        except tk.TclError:
            pass
    ghost_btn(row, "لصق", "paste", paste).pack(side="left")
    ghost_btn(row, "", "clear", lambda: url_var.set("")).pack(
        side="left", padx=(6, 0))
    url_entry = entry(row, url_var)
    url_entry.pack(side="right", fill="x", expand=True, padx=(0, 8), ipady=7)
    url_entry.focus_set()

    # options row (RTL order)
    row = tk.Frame(inner, bg=T["panel"])
    row.pack(fill="x", pady=(0, 12))
    if "film" in images:
        tk.Label(row, image=images["film"], bg=T["panel"]).pack(side="right")
    label(row, "الجودة", 11, bold=True).pack(side="right", padx=6)
    quality_var = tk.StringVar(value="best")
    ttk.Combobox(row, textvariable=quality_var, values=QUALITIES,
                 state="readonly", width=7, style="Dark.TCombobox",
                 font=F(11)).pack(side="right")

    def check(parent, text, var, icon):
        holder = tk.Frame(parent, bg=T["panel"])
        holder.pack(side="right", padx=(0, 18))
        tk.Checkbutton(holder, text=ar(text), variable=var, bg=T["panel"],
                       fg=T["text"], font=F(11), selectcolor=T["accent_dark"],
                       activebackground=T["panel"],
                       activeforeground=T["text"], bd=0,
                       highlightthickness=0, cursor="hand2").pack(side="right")
        if icon in images:
            tk.Label(holder, image=images[icon],
                     bg=T["panel"]).pack(side="right", padx=(0, 2))
        return holder

    audio_var, subs_var, playlist_var = (tk.BooleanVar() for _ in range(3))
    check(row, "صوت MP3", audio_var, "music")
    check(row, "ترجمة عربية", subs_var, "captions")
    check(row, "قائمة كاملة", playlist_var, "playlist")

    # folder row
    row = tk.Frame(inner, bg=T["panel"])
    row.pack(fill="x")
    if "folder" in images:
        tk.Label(row, image=images["folder"], bg=T["panel"]).pack(side="right")
    label(row, "مجلد الحفظ", 11, bold=True).pack(side="right", padx=6)
    out_var = tk.StringVar(value=str(Path.home() / "Downloads"))

    def browse():
        chosen = filedialog.askdirectory(initialdir=out_var.get())
        if chosen:
            out_var.set(chosen)

    def open_folder():
        target = out_var.get()
        opener = ("explorer" if sys.platform.startswith("win") else
                  "open" if sys.platform == "darwin" else "xdg-open")
        try:
            subprocess.Popen([opener, target])
        except OSError:
            pass

    ghost_btn(row, "اختر", None, browse).pack(side="left")
    ghost_btn(row, "", "open", open_folder).pack(side="left", padx=(6, 0))
    entry(row, out_var).pack(side="right", fill="x", expand=True,
                             padx=(0, 8), ipady=6)

    # --- download button ---
    btn = tk.Button(outer, text=ar("حمّل الآن"),
                    image=images.get("download"), compound="right",
                    bg=T["accent"], fg="white", font=F(15, bold=True),
                    activebackground=T["accent_dark"], activeforeground="white",
                    relief="flat", bd=0, pady=11, cursor="hand2")
    btn.pack(fill="x", pady=(2, 10))
    btn.bind("<Enter>", lambda _e: btn["state"] == "normal"
             and btn.configure(bg=T["accent_dark"]))
    btn.bind("<Leave>", lambda _e: btn["state"] == "normal"
             and btn.configure(bg=T["accent"]))

    # --- progress + status ---
    prog_row = tk.Frame(outer, bg=T["bg"])
    prog_row.pack(fill="x")
    status_var = tk.StringVar(value=ar("جاهز"))
    tk.Label(prog_row, textvariable=status_var, bg=T["bg"], fg=T["muted"],
             font=F(10)).pack(side="right")
    pct_var = tk.StringVar(value="")
    tk.Label(prog_row, textvariable=pct_var, bg=T["bg"],
             fg=T["accent_hi"], font=F(10, bold=True)).pack(side="left")
    progress = ttk.Progressbar(outer, style="Dark.Horizontal.TProgressbar",
                               maximum=100, value=0)
    progress.pack(fill="x", pady=(4, 10))

    label(outer, "حمّل فقط المحتوى الذي تملكه أو لك حق حفظه.",
          9, color=T["muted"]).pack(side="bottom", anchor="e", pady=(8, 0))

    # --- log card ---
    log_card = card(outer)
    log_card.pack(fill="both", expand=True)
    log = tk.Text(log_card, height=10, bg=T["entry"], fg=T["muted"],
                  font=("DejaVu Sans Mono", 9), relief="flat", bd=0,
                  padx=10, pady=8, state="disabled", wrap="word")
    log.pack(fill="both", expand=True, padx=1, pady=1)
    log.tag_configure("ok", foreground=T["ok"])
    log.tag_configure("err", foreground=T["danger"])
    log.tag_configure("info", foreground=T["accent_hi"])

    def write(line: str, tag: str | None = None) -> None:
        log.configure(state="normal")
        log.insert("end", line + "\n", tag or ())
        log.see("end")
        log.configure(state="disabled")

    # --- download worker (queue -> UI thread) ---
    events: queue.Queue = queue.Queue()

    def worker() -> None:
        url = url_var.get().strip()
        if not url.startswith(("http://", "https://")):
            events.put(("error", ar("أدخل رابطًا صحيحًا يبدأ بـ http")))
            return
        try:
            cmd = build_command(
                url, quality=quality_var.get(), audio=audio_var.get(),
                output=out_var.get(), subs="ar" if subs_var.get() else None,
                playlist=playlist_var.get())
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
                    write(ar("بدأ التحميل…"), "info")
                    status_var.set(ar("جارٍ التحميل…"))
                elif kind == "line":
                    parsed = parse_progress(payload)
                    if parsed:
                        pct, speed, eta = parsed
                        progress.configure(value=pct)
                        pct_var.set(f"{pct:.0f}%")
                        bits = [b for b in (speed, f"ETA {eta}" if eta else "")
                                if b]
                        status_var.set("  ".join(bits) or ar("جارٍ التحميل…"))
                    elif payload.strip():
                        write(payload)
                elif kind == "error":
                    messagebox.showerror(ar("خطأ"), payload)
                    btn.configure(state="normal", bg=T["accent"])
                    status_var.set(ar("جاهز"))
                elif kind == "done":
                    ok = payload == 0
                    progress.configure(value=100 if ok else 0)
                    pct_var.set("100%" if ok else "")
                    status_var.set(ar("كمل بنجاح" if ok else "فشل التحميل"))
                    write(ar("كمل بنجاح ✓" if ok else f"فشل ({payload})"),
                          "ok" if ok else "err")
                    btn.configure(state="normal", bg=T["accent"])
        except queue.Empty:
            pass
        root.after(80, poll)

    def start() -> None:
        btn.configure(state="disabled", bg=T["panel2"])
        progress.configure(value=0)
        pct_var.set("")
        threading.Thread(target=worker, daemon=True).start()

    btn.configure(command=start)
    root.bind("<Return>", lambda _e: btn["state"] == "normal" and start())
    root.after(80, poll)

    return {"url": url_var, "quality": quality_var, "audio": audio_var,
            "subs": subs_var, "playlist": playlist_var, "out": out_var,
            "status": status_var, "pct": pct_var, "progress": progress,
            "write": write, "button": btn, "images": images}


def run_gui() -> int:
    import tkinter as tk
    root = tk.Tk()
    build_gui(root)
    root.mainloop()
    return 0


# -------------------------------------------------------------------- CLI --
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="arab-downloader",
        description="نزّلها — أداة تحميل فيديو بالعربية (بلا وسيطات = واجهة رسومية)")
    p.add_argument("urls", nargs="*", help="روابط الفيديو")
    p.add_argument("-q", "--quality", default="best", choices=QUALITIES)
    p.add_argument("-a", "--audio", action="store_true", help="صوت فقط MP3")
    p.add_argument("-o", "--output", default=".", help="مجلد الحفظ")
    p.add_argument("-p", "--playlist", action="store_true", help="قائمة كاملة")
    p.add_argument("--subs", metavar="ar,en", help="ترجمة مصاحبة")
    p.add_argument("--gui", action="store_true", help="فتح الواجهة الرسومية")
    p.add_argument("-V", "--version", action="version",
                   version=f"arab-downloader {VERSION}")
    args = p.parse_args(argv)

    if args.gui or not args.urls:
        return run_gui()
    failures = 0
    for url in args.urls:
        code = download(url, quality=args.quality, audio=args.audio,
                        output=args.output, subs=args.subs,
                        playlist=args.playlist)
        failures += code != 0
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
