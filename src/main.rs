//! arab-dl — أداة تحميل فيديو بواجهة عربية (Rust core + yt-dlp backend).
//!
//! Legal use only: download content you own or have the right to save.
//! This tool does not bypass DRM or paywalls; it drives yt-dlp, which
//! fetches the clean stream the source itself provides (no watermark
//! when the platform serves one).

use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::{exit, Command, Stdio};

const VERSION: &str = env!("CARGO_PKG_VERSION");

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Lang {
    Ar,
    En,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Mode {
    Download,
    Audio,
    Info,
    Formats,
}

#[derive(Debug, Clone)]
struct Config {
    lang: Lang,
    mode: Mode,
    quality: String, // best | 1080 | 720 | 480 | 360
    output_dir: PathBuf,
    playlist: bool,
    subtitles: Option<String>, // e.g. "ar,en"
    thumbnail: bool,
    urls: Vec<String>,
    batch_file: Option<PathBuf>,
    extra: Vec<String>, // passed through to yt-dlp after `--`
}

impl Default for Config {
    fn default() -> Self {
        Config {
            lang: Lang::Ar,
            mode: Mode::Download,
            quality: "best".to_string(),
            output_dir: PathBuf::from("."),
            playlist: false,
            subtitles: None,
            thumbnail: false,
            urls: Vec::new(),
            batch_file: None,
            extra: Vec::new(),
        }
    }
}

fn msg(lang: Lang, ar: &'static str, en: &'static str) -> &'static str {
    match lang {
        Lang::Ar => ar,
        Lang::En => en,
    }
}

fn print_help(lang: Lang) {
    match lang {
        Lang::Ar => println!(
            "arab-dl {VERSION} — نزّلها 🎬 أداة تحميل فيديو بالعربية

الاستعمال:
  arab-dl [خيارات] <رابط> [رابط...]

الخيارات:
  -q, --quality <best|1080|720|480|360>   الجودة (الافتراضي: best)
  -a, --audio                              صوت فقط MP3
  -i, --info                               معلومات الفيديو بلا تحميل
  -F, --formats                            قائمة الصيغ المتوفرة
  -o, --output <مجلد>                      مجلد الحفظ (الافتراضي: الحالي)
  -p, --playlist                           تحميل قائمة التشغيل كاملة
      --subs <ar,en>                       ترجمة مصاحبة (مثال: ar أو ar,en)
      --thumb                              تحميل الصورة المصغرة أيضًا
  -b, --batch <ملف>                        روابط من ملف نصي (رابط في كل سطر)
      --lang <ar|en>                       لغة الواجهة (الافتراضي: ar)
  -h, --help                               هذه المساعدة
  -V, --version                            الإصدار
  -- <خيارات yt-dlp>                       تمرير مباشر إلى yt-dlp

أمثلة:
  arab-dl https://youtu.be/VIDEO
  arab-dl -q 720 -o ~/Videos https://example.com/video
  arab-dl -a --subs ar https://example.com/video

ملاحظة قانونية: حمّل فقط المحتوى الذي تملكه أو لك حق حفظه.
الأداة لا تتجاوز DRM ولا الجدران المدفوعة."
        ),
        Lang::En => println!(
            "arab-dl {VERSION} — Arabic-first video downloader

Usage:
  arab-dl [options] <url> [url...]

Options:
  -q, --quality <best|1080|720|480|360>   Quality (default: best)
  -a, --audio                              Audio only (MP3)
  -i, --info                               Show info, do not download
  -F, --formats                            List available formats
  -o, --output <dir>                       Output directory (default: .)
  -p, --playlist                           Download whole playlist
      --subs <ar,en>                       Subtitles (e.g. ar or ar,en)
      --thumb                              Also download thumbnail
  -b, --batch <file>                       URLs from a text file (one per line)
      --lang <ar|en>                       Interface language (default: ar)
  -h, --help                               This help
  -V, --version                            Version
  -- <yt-dlp options>                      Pass through to yt-dlp

Legal note: only download content you own or have the right to save.
This tool does not bypass DRM or paywalls."
        ),
    }
}

/// A URL we are willing to hand to yt-dlp: http(s) only, no shell tricks.
/// (Arguments are passed as argv, never through a shell, so this is
/// defence in depth, not the only line.)
fn valid_url(u: &str) -> bool {
    (u.starts_with("https://") || u.starts_with("http://"))
        && u.len() > 10
        && !u.chars().any(|c| c.is_whitespace() || c == '"' || c == '\'')
        && u[8..].contains('.')
}

/// yt-dlp format selector for a quality preset.
fn format_selector(quality: &str) -> String {
    match quality {
        "best" => "bestvideo+bestaudio/best".to_string(),
        h @ ("1080" | "720" | "480" | "360") => {
            format!("bestvideo[height<={h}]+bestaudio/best[height<={h}]/best")
        }
        other => other.to_string(), // raw selector passthrough
    }
}

fn parse_args(args: &[String]) -> Result<Config, String> {
    let mut cfg = Config::default();
    let mut i = 0;
    while i < args.len() {
        let a = &args[i];
        let next = |i: &mut usize, name: &str| -> Result<String, String> {
            *i += 1;
            args.get(*i)
                .cloned()
                .ok_or_else(|| format!("missing value for {name}"))
        };
        match a.as_str() {
            "-h" | "--help" => {
                print_help(cfg.lang);
                exit(0);
            }
            "-V" | "--version" => {
                println!("arab-dl {VERSION}");
                exit(0);
            }
            "-a" | "--audio" => cfg.mode = Mode::Audio,
            "-i" | "--info" => cfg.mode = Mode::Info,
            "-F" | "--formats" => cfg.mode = Mode::Formats,
            "-p" | "--playlist" => cfg.playlist = true,
            "--thumb" => cfg.thumbnail = true,
            "-q" | "--quality" => cfg.quality = next(&mut i, "--quality")?,
            "-o" | "--output" => cfg.output_dir = PathBuf::from(next(&mut i, "--output")?),
            "--subs" => cfg.subtitles = Some(next(&mut i, "--subs")?),
            "-b" | "--batch" => cfg.batch_file = Some(PathBuf::from(next(&mut i, "--batch")?)),
            "--lang" => {
                cfg.lang = match next(&mut i, "--lang")?.as_str() {
                    "en" => Lang::En,
                    _ => Lang::Ar,
                }
            }
            "--" => {
                cfg.extra.extend_from_slice(&args[i + 1..]);
                break;
            }
            _ if a.starts_with('-') => return Err(format!("unknown option: {a}")),
            _ => cfg.urls.push(a.clone()),
        }
        i += 1;
    }
    if let Some(file) = &cfg.batch_file {
        let text = fs::read_to_string(file)
            .map_err(|e| format!("cannot read batch file {}: {e}", file.display()))?;
        for line in text.lines() {
            let line = line.trim();
            if !line.is_empty() && !line.starts_with('#') {
                cfg.urls.push(line.to_string());
            }
        }
    }
    Ok(cfg)
}

/// Build the yt-dlp argv (without the program name) for one URL.
fn ytdlp_args(cfg: &Config, url: &str) -> Vec<String> {
    let mut v: Vec<String> = vec![
        "--no-warnings".into(),
        "--restrict-filenames".into(),
        "--progress".into(),
    ];
    if !cfg.playlist {
        v.push("--no-playlist".into());
    }
    match cfg.mode {
        Mode::Info => {
            v.extend([
                "--dump-single-json".into(),
                "--no-download".into(),
            ]);
        }
        Mode::Formats => v.push("-F".into()),
        Mode::Audio => {
            v.extend([
                "-x".into(),
                "--audio-format".into(),
                "mp3".into(),
                "--audio-quality".into(),
                "0".into(),
                "-f".into(),
                "bestaudio/best".into(),
            ]);
        }
        Mode::Download => {
            v.extend([
                "-f".into(),
                format_selector(&cfg.quality),
                "--merge-output-format".into(),
                "mp4".into(),
            ]);
        }
    }
    if cfg.mode == Mode::Download || cfg.mode == Mode::Audio {
        let template = cfg
            .output_dir
            .join("%(title).120B [%(id)s].%(ext)s")
            .to_string_lossy()
            .into_owned();
        v.extend(["-o".into(), template]);
        if let Some(subs) = &cfg.subtitles {
            v.extend([
                "--write-subs".into(),
                "--write-auto-subs".into(),
                "--sub-langs".into(),
                subs.clone(),
                "--convert-subs".into(),
                "srt".into(),
            ]);
        }
        if cfg.thumbnail {
            v.push("--write-thumbnail".into());
        }
        v.push("--embed-metadata".into());
    }
    v.extend(cfg.extra.iter().cloned());
    v.push(url.to_string());
    v
}

/// Find a yt-dlp launcher: `yt-dlp` on PATH, else `python3 -m yt_dlp`.
fn find_ytdlp() -> Option<Vec<String>> {
    if which("yt-dlp").is_some() {
        return Some(vec!["yt-dlp".to_string()]);
    }
    for py in ["python3", "python"] {
        if which(py).is_some() {
            let ok = Command::new(py)
                .args(["-c", "import yt_dlp"])
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .status()
                .map(|s| s.success())
                .unwrap_or(false);
            if ok {
                return Some(vec![py.to_string(), "-m".to_string(), "yt_dlp".to_string()]);
            }
        }
    }
    None
}

fn which(prog: &str) -> Option<PathBuf> {
    let path = env::var_os("PATH")?;
    env::split_paths(&path)
        .map(|d| d.join(prog))
        .find(|p| is_executable(p))
}

#[cfg(unix)]
fn is_executable(p: &Path) -> bool {
    use std::os::unix::fs::PermissionsExt;
    fs::metadata(p)
        .map(|m| m.is_file() && m.permissions().mode() & 0o111 != 0)
        .unwrap_or(false)
}

#[cfg(not(unix))]
fn is_executable(p: &Path) -> bool {
    p.is_file()
}

fn run(cfg: &Config) -> i32 {
    if cfg.urls.is_empty() {
        eprintln!(
            "{}",
            msg(
                cfg.lang,
                "❌ ما كاش رابط. جرّب: arab-dl --help",
                "❌ No URL given. Try: arab-dl --help"
            )
        );
        return 2;
    }
    let bad: Vec<&String> = cfg.urls.iter().filter(|u| !valid_url(u)).collect();
    if !bad.is_empty() {
        for u in bad {
            eprintln!(
                "{} {u}",
                msg(cfg.lang, "❌ رابط غير صالح:", "❌ Invalid URL:")
            );
        }
        return 2;
    }
    let Some(launcher) = find_ytdlp() else {
        eprintln!(
            "{}",
            msg(
                cfg.lang,
                "❌ yt-dlp غير مثبت. ثبّته: pip install -U yt-dlp",
                "❌ yt-dlp not found. Install it: pip install -U yt-dlp"
            )
        );
        return 3;
    };
    if cfg.mode == Mode::Download || cfg.mode == Mode::Audio {
        if let Err(e) = fs::create_dir_all(&cfg.output_dir) {
            eprintln!("❌ {}: {e}", cfg.output_dir.display());
            return 3;
        }
    }

    let total = cfg.urls.len();
    let mut failures = 0;
    for (idx, url) in cfg.urls.iter().enumerate() {
        println!(
            "\n🎬 [{}/{}] {} {url}",
            idx + 1,
            total,
            msg(cfg.lang, "نحمّل:", "Downloading:")
        );
        let status = Command::new(&launcher[0])
            .args(&launcher[1..])
            .args(ytdlp_args(cfg, url))
            .stdin(Stdio::null())
            .status();
        match status {
            Ok(s) if s.success() => println!(
                "✅ {}",
                msg(cfg.lang, "كمل بنجاح", "Done")
            ),
            Ok(s) => {
                failures += 1;
                eprintln!(
                    "❌ {} ({})",
                    msg(cfg.lang, "فشل التحميل", "Download failed"),
                    s.code().map(|c| c.to_string()).unwrap_or_else(|| "?".into())
                );
            }
            Err(e) => {
                failures += 1;
                eprintln!("❌ {e}");
            }
        }
    }
    if failures == 0 {
        println!(
            "\n🏁 {} ({total}/{total})",
            msg(cfg.lang, "كلشي كمل", "All done")
        );
        0
    } else {
        eprintln!(
            "\n⚠️ {failures}/{total} {}",
            msg(cfg.lang, "فشلوا", "failed")
        );
        1
    }
}

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    match parse_args(&args) {
        Ok(cfg) => exit(run(&cfg)),
        Err(e) => {
            eprintln!("❌ {e}\nجرّب: arab-dl --help");
            exit(2);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn args(v: &[&str]) -> Vec<String> {
        v.iter().map(|s| s.to_string()).collect()
    }

    #[test]
    fn url_validation() {
        assert!(valid_url("https://youtu.be/abc123"));
        assert!(valid_url("http://example.com/v"));
        assert!(!valid_url("ftp://example.com/v"));
        assert!(!valid_url("javascript:alert(1)"));
        assert!(!valid_url("https://exa mple.com"));
        assert!(!valid_url("https://nodot"));
        assert!(!valid_url(""));
    }

    #[test]
    fn quality_selectors() {
        assert_eq!(format_selector("best"), "bestvideo+bestaudio/best");
        assert!(format_selector("720").contains("height<=720"));
        assert!(format_selector("360").contains("height<=360"));
        assert_eq!(format_selector("137+140"), "137+140");
    }

    #[test]
    fn parse_basic() {
        let cfg = parse_args(&args(&["-q", "720", "-a", "https://example.com/v"])).unwrap();
        assert_eq!(cfg.quality, "720");
        assert_eq!(cfg.mode, Mode::Audio);
        assert_eq!(cfg.urls.len(), 1);
    }

    #[test]
    fn parse_passthrough_and_lang() {
        let cfg = parse_args(&args(&[
            "--lang", "en", "https://example.com/v", "--", "--cookies-from-browser", "firefox",
        ]))
        .unwrap();
        assert_eq!(cfg.lang, Lang::En);
        assert_eq!(cfg.extra, args(&["--cookies-from-browser", "firefox"]));
    }

    #[test]
    fn parse_unknown_option_errors() {
        assert!(parse_args(&args(&["--nope"])).is_err());
        assert!(parse_args(&args(&["-q"])).is_err());
    }

    #[test]
    fn ytdlp_args_audio_and_subs() {
        let cfg = parse_args(&args(&[
            "-a", "--subs", "ar,en", "-o", "/tmp/out", "https://example.com/v",
        ]))
        .unwrap();
        let v = ytdlp_args(&cfg, "https://example.com/v");
        assert!(v.contains(&"--audio-format".to_string()));
        assert!(v.contains(&"ar,en".to_string()));
        assert!(v.contains(&"--no-playlist".to_string()));
        assert_eq!(v.last().unwrap(), "https://example.com/v");
    }

    #[test]
    fn ytdlp_args_playlist_removes_no_playlist() {
        let cfg = parse_args(&args(&["-p", "https://example.com/list"])).unwrap();
        let v = ytdlp_args(&cfg, "https://example.com/list");
        assert!(!v.contains(&"--no-playlist".to_string()));
    }
}
