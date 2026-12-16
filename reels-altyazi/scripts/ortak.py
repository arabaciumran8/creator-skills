"""Ortak yardımcılar: ffmpeg bulma, video bilgisi okuma, renk paletleri."""
import json, os, re, shutil, subprocess, sys

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(SKILL_DIR, "fonts")
VARSAYILAN_SANS = os.path.join(FONT_DIR, "Outfit-Bold.ttf")
VARSAYILAN_VURGU = os.path.join(FONT_DIR, "Fraunces-ExtraBoldItalic.ttf")


def ffmpeg_yolu():
    """Sistemdeki ffmpeg'i, yoksa imageio-ffmpeg'in getirdiği ffmpeg'i döndürür."""
    p = shutil.which("ffmpeg")
    if p:
        return p
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "imageio-ffmpeg"], check=False)
    try:
        import imageio_ffmpeg  # type: ignore
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("HATA: ffmpeg bulunamadı ve 'pip install imageio-ffmpeg' de çalışmadı. "
                 "ffmpeg kurun (Mac: brew install ffmpeg, Windows: winget install ffmpeg).")


def video_bilgisi(video):
    """Görüntülenen (döndürme uygulanmış) genişlik, yükseklik, fps, süre ve ses var mı."""
    ff = ffmpeg_yolu()
    r = subprocess.run([ff, "-hide_banner", "-i", video], capture_output=True, text=True, errors="replace")
    t = r.stderr
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", t)
    if not m:
        sys.exit(f"HATA: video okunamadı: {video}\n{t[-800:]}")
    sure = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    vline = next((l for l in t.splitlines() if re.search(r"Stream #.*Video:", l)), None)
    if vline is None:
        sys.exit("HATA: dosyada görüntü akışı yok.")
    wh = re.search(r",\s*(\d{2,5})x(\d{2,5})", vline)
    w, h = int(wh.group(1)), int(wh.group(2))
    fm = re.search(r"([\d.]+)\s*fps", vline) or re.search(r"([\d.]+)\s*tbr", vline)
    fps = float(fm.group(1)) if fm else 30.0
    if fps <= 0 or fps > 240:
        fps = 30.0
    rot = 0
    rm = re.search(r"rotation of\s*(-?[\d.]+)", t) or re.search(r"rotate\s*:\s*(-?\d+)", t)
    if rm:
        rot = int(round(float(rm.group(1)))) % 360
    if rot in (90, 270):
        w, h = h, w
    ses = re.search(r"Stream #.*Audio:", t) is not None
    return {"w": w, "h": h, "fps": fps, "sure": sure, "ses": ses}


# Vurgu paletleri: gradyan (üstten alta 4 renk), parıltı rengi, düz renk
PALETLER = {
    "turuncu": {"grad": ["#FFF3C4", "#FFC94A", "#FF8A1F", "#C9480C"], "glow": "#FF9A2E", "duz": "#FFA62B"},
    "altin":   {"grad": ["#FFF6D5", "#FFD86B", "#F5A623", "#9C5A08"], "glow": "#FFC24A", "duz": "#FFC845"},
    "mavi":    {"grad": ["#E6FBFF", "#7FE3FF", "#2AA8FF", "#1456D6"], "glow": "#3DB8FF", "duz": "#3FB6FF"},
    "mor":     {"grad": ["#F6E8FF", "#C99BFF", "#9A5CFF", "#5B21C9"], "glow": "#A66BFF", "duz": "#A874FF"},
    "pembe":   {"grad": ["#FFE6F2", "#FF8CC6", "#FF3D8B", "#C2185B"], "glow": "#FF4F9A", "duz": "#FF5FA2"},
    "yesil":   {"grad": ["#EFFFE6", "#9BF27A", "#3FCF5A", "#11823B"], "glow": "#4BE07A", "duz": "#4FE07F"},
    "kirmizi": {"grad": ["#FFE5E0", "#FF8A7A", "#FF3B30", "#B3140B"], "glow": "#FF4A3D", "duz": "#FF4D40"},
    "sari":    {"grad": ["#FFFDE0", "#FFF06A", "#FFD21F", "#C99700"], "glow": "#FFE03A", "duz": "#FFE03A"},
    "turkuaz": {"grad": ["#E0FFFB", "#7DF5E6", "#1FD1C1", "#0B8A85"], "glow": "#2DE0CF", "duz": "#33E0D0"},
}
EN_TR = {"orange": "turuncu", "gold": "altin", "blue": "mavi", "purple": "mor", "pink": "pembe",
         "green": "yesil", "red": "kirmizi", "yellow": "sari", "turquoise": "turkuaz", "teal": "turkuaz",
         "altın": "altin", "yeşil": "yesil", "kırmızı": "kirmizi", "sarı": "sari", "lacivert": "mavi"}


def _hex(c):
    c = c.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", c):
        raise ValueError(c)
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, k):
    return tuple(int(round(a[i] + (b[i] - a[i]) * k)) for i in range(3))


def palet(ad_veya_hex):
    """'mavi', 'blue' ya da '#33AAFF' alır; {grad:[rgb x4], glow:rgb, duz:rgb} döndürür."""
    s = (ad_veya_hex or "turuncu").strip().lower()
    s = EN_TR.get(s, s)
    if s in PALETLER:
        p = PALETLER[s]
        return {"grad": [_hex(c) for c in p["grad"]], "glow": _hex(p["glow"]), "duz": _hex(p["duz"])}
    try:
        base = _hex(s)
    except ValueError:
        sys.exit(f"HATA: renk anlaşılamadı: {ad_veya_hex}. Örnek: mavi, turuncu, mor, pembe, yesil, #33AAFF")
    white, black = (255, 255, 255), (0, 0, 0)
    return {"grad": [_mix(base, white, 0.82), _mix(base, white, 0.35), base, _mix(base, black, 0.38)],
            "glow": base, "duz": base}


def oku_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def yaz_json(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def eksik_harfler(font_yolu, metin):
    """Fontta olmayan karakterleri döndürür (ör. Türkçe ğ, ş, ı, İ)."""
    try:
        from fontTools.ttLib import TTFont  # type: ignore
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "fonttools"], check=False)
        try:
            from fontTools.ttLib import TTFont  # type: ignore
        except ImportError:
            return []
    try:
        f = TTFont(font_yolu, fontNumber=0, lazy=True)
        cmap = f.getBestCmap() or {}
    except Exception:
        return []
    return sorted({c for c in metin if not c.isspace() and ord(c) not in cmap})
