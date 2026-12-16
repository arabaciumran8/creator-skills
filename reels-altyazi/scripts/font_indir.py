#!/usr/bin/env python3
"""Google Fonts'tan istenen ailenin tek bir kalınlık/stil dosyasını (.ttf) indirir.

Kullanım:
  python3 font_indir.py --aile "Playfair Display" --kalinlik 800 --italik evet --klasor ozel_fontlar
Çıktı: indirilen .ttf dosyasının yolu (son satırda). İndirme olmazsa kullanıcıdan font dosyasını isteyin.

Denenen yollar: 1) fonts.googleapis.com (css2 -> ttf)  2) npm paketi @expo-google-fonts/<aile>
"""
import argparse, glob, os, re, shutil, subprocess, sys, tarfile, tempfile, urllib.request

AD = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold",
      700: "Bold", 800: "ExtraBold", 900: "Black"}


def google_css(aile, w, italik, klasor):
    fam = aile.strip().replace(" ", "+")
    url = f"https://fonts.googleapis.com/css2?family={fam}:ital,wght@{1 if italik else 0},{w}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/4.0"})  # eski UA -> .ttf döner
    css = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
    m = re.findall(r"url\((https://[^)]+\.ttf)\)", css)
    if not m:
        raise RuntimeError("css içinde ttf yok")
    hedef = os.path.join(klasor, f"{aile.replace(' ', '')}-{w}{'Italic' if italik else ''}.ttf")
    with urllib.request.urlopen(m[0], timeout=30) as r, open(hedef, "wb") as f:
        f.write(r.read())
    return hedef


def npm_expo(aile, w, italik, klasor):
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm yok")
    slug = re.sub(r"[^a-z0-9]+", "-", aile.lower()).strip("-")
    tmp = tempfile.mkdtemp()
    subprocess.run([npm, "pack", f"@expo-google-fonts/{slug}", "--silent"], cwd=tmp, check=True,
                   capture_output=True, timeout=120)
    tgz = glob.glob(os.path.join(tmp, "*.tgz"))[0]
    with tarfile.open(tgz) as t:
        try:
            t.extractall(tmp, filter="data")
        except TypeError:
            t.extractall(tmp)
    stil = f"{w}{AD[w]}" + ("_Italic" if italik else "")
    adaylar = [p for p in glob.glob(os.path.join(tmp, "package", "**", "*.ttf"), recursive=True)
               if os.path.basename(p).endswith(f"_{stil}.ttf")]
    if not adaylar:
        raise RuntimeError(f"{stil} stili bu ailede yok")
    hedef = os.path.join(klasor, os.path.basename(adaylar[0]))
    shutil.copy(adaylar[0], hedef)
    return hedef


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aile", required=True, help='ör. "Playfair Display", "Montserrat"')
    ap.add_argument("--kalinlik", type=int, default=700, help="100..900")
    ap.add_argument("--italik", default="hayir")
    ap.add_argument("--klasor", default="ozel_fontlar")
    a = ap.parse_args()
    w = min(AD, key=lambda k: abs(k - a.kalinlik))
    italik = a.italik.lower() in ("evet", "e", "yes", "true", "1")
    os.makedirs(a.klasor, exist_ok=True)
    hatalar = []
    # önce istenen kalınlık, sonra en yakın kalınlıklar; italik yoksa en sonda düz hâli
    denemeler = [(k, italik) for k in sorted(AD, key=lambda k: (abs(k - w), -k))]
    if italik:
        denemeler += [(k, False) for k in sorted(AD, key=lambda k: (abs(k - w), -k))]
    for kw, it in denemeler:
        for fn in (google_css, npm_expo):
            try:
                p = fn(a.aile, kw, it, a.klasor)
                if (kw, it) != (w, italik):
                    print(f"NOT: {w}{' italik' if italik else ''} yok; en yakın stil indirildi: {kw}{' italik' if it else ' (italik değil)'}")
                print("TAMAM:", p)
                print(p)
                return
            except Exception as e:
                hatalar.append(f"{kw}{'i' if it else ''} {fn.__name__}: {type(e).__name__}: {str(e)[:120]}")
        if len(hatalar) >= 4 and all("404" in h or "Not Found" in h or "npm yok" in h or "E404" in h for h in hatalar):
            break   # aile hiç bulunamıyor, diğer kalınlıkları denemeye gerek yok
    print("İNDİRİLEMEDİ:\n  " + "\n  ".join(hatalar[-6:]))
    print("Kullanıcıdan .ttf / .otf dosyasını yüklemesini isteyin.")
    sys.exit(2)


if __name__ == "__main__":
    main()
