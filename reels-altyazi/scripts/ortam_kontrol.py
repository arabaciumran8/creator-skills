#!/usr/bin/env python3
"""Gerekli araçları kontrol eder, eksikleri pip ile kurmayı dener.
Gerekli: Python 3.8+, Pillow, ffmpeg (sistem ya da imageio-ffmpeg), fontTools.
Transkript için: faster-whisper (ilk çalıştırmada modeli internetten indirir)."""
import importlib, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def pip(paket):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", paket], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def var_mi(modul, paket):
    try:
        importlib.import_module(modul)
        return True
    except ImportError:
        pip(paket)
        try:
            importlib.import_module(modul)
            return True
        except ImportError:
            return False


def main():
    ok = True
    print("Python:", sys.version.split()[0])
    if sys.version_info < (3, 8):
        print("  HATA: Python 3.8 ya da üstü gerekli"); ok = False
    for modul, paket in (("PIL", "pillow"), ("fontTools", "fonttools")):
        d = var_mi(modul, paket)
        print(f"{paket}:", "var" if d else "YOK"); ok &= d
    from ortak import ffmpeg_yolu
    ff = ffmpeg_yolu()
    r = subprocess.run([ff, "-hide_banner", "-encoders"], capture_output=True, text=True)
    x264 = "libx264" in r.stdout
    print("ffmpeg:", ff, "| libx264:", "var" if x264 else "YOK")
    ok &= x264
    fw = var_mi("faster_whisper", "faster-whisper")
    print("faster-whisper:", "var" if fw else "YOK (transkript için yedek yol: konuşma metni)")
    print("SONUÇ:", "HAZIR" if ok else "EKSİK VAR (yukarıya bakın)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
