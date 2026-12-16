#!/usr/bin/env python3
"""Vurgulu pop-up altyazıyı videonun üstüne yakar.

Kullanım:
  python3 render.py --video girdi.mp4 --parcalar parcalar.json --cikti cikti.mp4 \
      --renk mavi --gradyan evet [--sans font.ttf --vurgu font.ttf] [--konum alt]
  Önizleme kareleri (videoyu render etmeden):
  python3 render.py ... --kareler 2.5,7,12 --kare-klasoru onizleme/

Motion: her kelime konuşulduğu anda aşağıdan yukarı yaylanarak (pop-up) büyüyüp belirir,
parça bitince hafifçe yukarı kayarak kaybolur (fade out).
"""
import argparse, math, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import VARSAYILAN_SANS, VARSAYILAN_VURGU, eksik_harfler, ffmpeg_yolu, oku_json, palet, video_bilgisi  # noqa: E402

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pillow"], check=False)
    from PIL import Image, ImageDraw, ImageFilter, ImageFont


# ---------------- yay (spring) eğrisi ----------------
def yay_tablosu(damping=13.0, stiffness=210.0, mass=0.7, sure=1.5, dt=1 / 1200):
    x, v, out = 0.0, 0.0, []
    n = int(sure / dt)
    for _ in range(n):
        a = (-stiffness * (x - 1.0) - damping * v) / mass
        v += a * dt
        x += v * dt
        out.append(x)
    return out, dt


YAY, YAY_DT = yay_tablosu()


def yay(t):
    if t <= 0:
        return 0.0
    i = int(t / YAY_DT)
    return YAY[i] if i < len(YAY) else 1.0


def kis(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


# ---------------- kelime görselleri ----------------
class KelimeCizici:
    def __init__(self, sans_yol, vurgu_yol, olcek, renk, gradyan, sans_kat=1.0, vurgu_kat=1.0):
        self.s = olcek
        self.sans_px = max(12, int(round(78 * olcek * sans_kat)))
        self.vurgu_px = max(14, int(round(104 * olcek * vurgu_kat)))
        self.f_sans = ImageFont.truetype(sans_yol, self.sans_px)
        self.f_vurgu = ImageFont.truetype(vurgu_yol, self.vurgu_px)
        self.p = palet(renk)
        self.gradyan = gradyan
        self.cache = {}

    def _maske(self, metin, font, pad):
        x0, y0, x1, y1 = font.getbbox(metin, anchor="ls")
        W, H = (x1 - x0) + 2 * pad, (y1 - y0) + 2 * pad
        m = Image.new("L", (max(1, W), max(1, H)), 0)
        ImageDraw.Draw(m).text((pad - x0, pad - y0), metin, font=font, fill=255, anchor="ls")
        adv = font.getlength(metin)
        return m, pad - y0, (pad - x0), adv, (y0, y1)

    @staticmethod
    def _katman(maske, renk, alfa, dx=0, dy=0, blur=0):
        W, H = maske.size
        a = maske
        if blur > 0:
            a = a.filter(ImageFilter.GaussianBlur(blur))
        if alfa < 1:
            a = a.point(lambda v: int(v * alfa))
        k = Image.new("RGBA", (W, H), renk + (0,))
        k.putalpha(a)
        if dx or dy:
            kk = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            kk.paste(k, (int(dx), int(dy)))
            k = kk
        return k

    def ciz(self, metin, vurgu):
        key = (metin, vurgu)
        if key in self.cache:
            return self.cache[key]
        s = self.s
        if not vurgu:
            pad = int(30 * s) + 4
            m, by, ox, adv, _ = self._maske(metin, self.f_sans, pad)
            img = Image.new("RGBA", m.size, (0, 0, 0, 0))
            img = Image.alpha_composite(img, self._katman(m, (0, 0, 0), 0.6, 0, 6 * s, blur=11 * s))
            img = Image.alpha_composite(img, self._katman(m, (0, 0, 0), 0.35, 0, 3 * s))
            img = Image.alpha_composite(img, self._katman(m, (0, 0, 0), 0.5, 0, 0, blur=1.2 * s))
            img = Image.alpha_composite(img, self._katman(m, (255, 255, 255), 1.0))
        else:
            pad = int(40 * s) + 6
            m, by, ox, adv, (y0, y1) = self._maske(metin, self.f_vurgu, pad)
            W, H = m.size
            img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            img = Image.alpha_composite(img, self._katman(m, self.p["glow"], 0.85, 0, 0, blur=16 * s))
            koyu = tuple(int(c * 0.3) for c in self.p["grad"][3])
            img = Image.alpha_composite(img, self._katman(m, (0, 0, 0), 0.55, 0, 8 * s, blur=9 * s))
            img = Image.alpha_composite(img, self._katman(m, koyu, 0.6, 0, 4 * s))
            if self.gradyan:
                g = Image.new("RGBA", (1, H))
                top, bot = by + y0, by + y1  # yazının üst ve alt sınırı
                stops = self.p["grad"]
                for y in range(H):
                    k = kis((y - top) / max(1, bot - top))
                    seg = min(2, int(k * 3))
                    kk = k * 3 - seg
                    a, b = stops[seg], stops[seg + 1]
                    g.putpixel((0, y), tuple(int(a[i] + (b[i] - a[i]) * kk) for i in range(3)) + (255,))
                g = g.resize((W, H))
                g.putalpha(m)
                img = Image.alpha_composite(img, g)
            else:
                img = Image.alpha_composite(img, self._katman(m, self.p["duz"], 1.0))
        res = (img, by, ox, adv)
        self.cache[key] = res
        return res


def yapistir(hedef, kaynak, x, y):
    """Kaynağı hedefin sınırlarına kırparak alfa ile bindirir."""
    W, H = hedef.size
    w, h = kaynak.size
    x, y = int(round(x)), int(round(y))
    sx0, sy0 = max(0, -x), max(0, -y)
    sx1, sy1 = min(w, W - x), min(h, H - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    hedef.alpha_composite(kaynak.crop((sx0, sy0, sx1, sy1)), dest=(x + sx0, y + sy0))


# ---------------- yerleşim ----------------
def yerlesim(chunk, ciz, max_w, bosluk, merkez_y_serit):
    kel = chunk["words"]
    spr = [ciz.ciz(k["w"], bool(k.get("vurgu"))) for k in kel]
    gen = [sp[3] for sp in spr]
    satirlar, cur, cw = [], [], 0.0
    for i, g in enumerate(gen):
        ek = g + (bosluk if cur else 0)
        if cur and cw + ek > max_w:
            satirlar.append(cur)
            cur, cw = [], 0.0
            ek = g
        cur.append(i)
        cw += ek
    if cur:
        satirlar.append(cur)
    satir_h = int(max(ciz.vurgu_px, ciz.sans_px) * 1.12)
    n = len(satirlar)
    ilk_taban = merkez_y_serit + int(0.36 * ciz.sans_px) - (n - 1) * satir_h / 2
    poz = [None] * len(kel)
    for li, sat in enumerate(satirlar):
        tw = sum(gen[i] for i in sat) + bosluk * (len(sat) - 1)
        x = (ciz_genislik_merkez[0] - tw / 2)
        taban = ilk_taban + li * satir_h
        for i in sat:
            poz[i] = (x, taban)
            x += gen[i] + bosluk
    return spr, poz


ciz_genislik_merkez = [0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--parcalar", required=True, help="parcala.py çıktısı (chunks)")
    ap.add_argument("--cikti", default=None)
    ap.add_argument("--renk", default="turuncu", help="mavi, turuncu, mor, pembe, yesil, kirmizi, sari, altin, turkuaz ya da #HEX")
    ap.add_argument("--gradyan", default="evet", help="evet / hayir")
    ap.add_argument("--sans", default=VARSAYILAN_SANS, help="düz metin fontu (.ttf/.otf)")
    ap.add_argument("--vurgu", default=VARSAYILAN_VURGU, help="vurgu fontu (.ttf/.otf)")
    ap.add_argument("--sans-boyut", type=float, default=1.0, help="düz metin boyut çarpanı")
    ap.add_argument("--vurgu-boyut", type=float, default=1.0, help="vurgu boyut çarpanı")
    ap.add_argument("--konum", default="alt", help="alt / orta / ust ya da 0-1 arası oran (dikey merkez)")
    ap.add_argument("--kareler", default=None, help="sadece önizleme: virgülle saniyeler, ör. 1.5,6,12")
    ap.add_argument("--kare-klasoru", default="onizleme")
    ap.add_argument("--crf", type=int, default=18)
    a = ap.parse_args()

    for f in (a.video, a.parcalar, a.sans, a.vurgu):
        if not os.path.exists(f):
            sys.exit(f"HATA: dosya yok: {f}")
    info = video_bilgisi(a.video)
    W, H, fps, sure = info["w"], info["h"], info["fps"], info["sure"]
    fps_out = min(fps, 60.0)
    olcek = min(W, H) / 1080.0
    gradyan = str(a.gradyan).strip().lower() in ("evet", "e", "yes", "y", "true", "1", "var")
    ciz = KelimeCizici(a.sans, a.vurgu, olcek, a.renk, gradyan, a.sans_boyut, a.vurgu_boyut)

    k = str(a.konum).strip().lower()
    dikey = W < H
    oran = {"alt": 0.725 if dikey else 0.82, "orta": 0.5, "ust": 0.24 if dikey else 0.16}.get(k)
    if oran is None:
        try:
            oran = float(k)
        except ValueError:
            sys.exit("HATA: --konum alt / orta / ust ya da 0-1 arası sayı olmalı")
    merkez = int(H * kis(oran, 0.08, 0.92))
    serit_h = int(min(H, max(ciz.vurgu_px * 3.4, 200)))
    serit_h -= serit_h % 2
    serit_y = int(kis(merkez - serit_h / 2, 0, H - serit_h))
    serit_y -= serit_y % 2
    merkez_serit = merkez - serit_y
    max_w = W * 0.80
    bosluk = 18 * olcek * a.sans_boyut
    ciz_genislik_merkez[0] = W / 2

    data = oku_json(a.parcalar)
    chunks = data["chunks"] if isinstance(data, dict) else data
    chunks = [c for c in chunks if c.get("words") and not c.get("gizle")]
    for c in chunks:
        c["s"] = min(w["s"] for w in c["words"])
        c["e"] = max(w["e"] for w in c["words"])
    chunks.sort(key=lambda c: c["s"])
    duz = "".join(w["w"] for c in chunks for w in c["words"] if not w.get("vurgu"))
    vur = "".join(w["w"] for c in chunks for w in c["words"] if w.get("vurgu"))
    for yol, metin, ad in ((a.sans, duz, "düz metin"), (a.vurgu, vur, "vurgu")):
        eks = eksik_harfler(yol, metin)
        if eks:
            sys.exit(f"HATA: {ad} fontunda şu karakterler yok: {' '.join(eks)} ({os.path.basename(yol)}). "
                     "Türkçe karakter destekleyen bir font seçin.")
    for i, c in enumerate(chunks):
        nxt = chunks[i + 1]["s"] if i + 1 < len(chunks) else sure + 1
        c["end"] = min(nxt, c["e"] + 0.6) if i + 1 < len(chunks) else min(sure, c["e"] + 1.0)
        c["_lay"] = yerlesim(c, ciz, max_w, bosluk, merkez_serit)

    def kare(t):
        img = Image.new("RGBA", (W, serit_h), (0, 0, 0, 0))
        anahtar = []
        for ci, c in enumerate(chunks):
            if not (c["s"] - 0.06 <= t < c["end"]):
                continue
            cik = kis((t - (c["end"] - 0.12)) / 0.12)
            lift = -18 * olcek * cik
            spr, poz = c["_lay"]
            for wi, w in enumerate(c["words"]):
                yerel = t - (w["s"] - 0.04)
                if yerel < 0:
                    continue
                p = yay(yerel)
                o = kis(yerel / 0.1) * (1 - cik)
                if o <= 0.003:
                    continue
                ty = (1 - p) * 46 * olcek + lift
                sc = 0.8 + 0.2 * p
                q = (ci, wi, round(ty, 1), round(sc, 3), round(o, 2))
                anahtar.append(q)
                im, by, ox, adv = spr[wi]
                x, taban = poz[wi]
                ax, ay = x + adv / 2, taban          # ölçek merkezi: kelimenin alt ortası
                sx, sy = ox + adv / 2, by
                if abs(sc - 1) > 0.002:
                    nw, nh = max(1, int(im.width * sc)), max(1, int(im.height * sc))
                    im2 = im.resize((nw, nh), Image.BILINEAR)
                else:
                    im2, sc = im, 1.0
                if o < 0.999:
                    im2 = im2.copy()
                    im2.putalpha(im2.getchannel("A").point(lambda v, o=o: int(v * o)))
                yapistir(img, im2, ax - sx * sc, ay - sy * sc + ty)
        return img, tuple(anahtar)

    # ---- önizleme kareleri ----
    if a.kareler:
        os.makedirs(a.kare_klasoru, exist_ok=True)
        ff = ffmpeg_yolu()
        for ts in [float(x) for x in a.kareler.split(",") if x.strip()]:
            tmp = os.path.join(a.kare_klasoru, f"_ham_{ts:.2f}.png")
            subprocess.run([ff, "-v", "error", "-y", "-ss", f"{ts:.3f}", "-i", a.video, "-frames:v", "1", tmp], check=True)
            bg = Image.open(tmp).convert("RGBA")
            if bg.size != (W, H):
                bg = bg.resize((W, H))
            ov, _ = kare(ts)
            bg.alpha_composite(ov, dest=(0, serit_y))
            out = os.path.join(a.kare_klasoru, f"kare_{ts:.2f}.jpg")
            bg.convert("RGB").save(out, quality=90)
            os.remove(tmp)
            print("önizleme:", out)
        return

    # ---- tam render ----
    cikti = a.cikti or os.path.splitext(a.video)[0] + "_altyazili.mp4"
    ff = ffmpeg_yolu()
    n = int(math.ceil(sure * fps_out)) + 2
    cmd = [ff, "-v", "error", "-y", "-i", a.video,
           "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{serit_h}", "-r", f"{fps_out:.6f}", "-i", "-",
           "-filter_complex",
           f"[1:v]format=rgba,setpts=PTS-STARTPTS[o];[0:v]setpts=PTS-STARTPTS[b];"
           f"[b][o]overlay=0:{serit_y}:eof_action=pass,scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p[v]",
           "-map", "[v]"]
    if info["ses"]:
        cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", str(a.crf), "-movflags", "+faststart", cikti]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    bos = bytes(W * serit_h * 4)
    onceki_anahtar, onceki = None, bos
    try:
        for i in range(n):
            t = i / fps_out
            img, key = kare(t)
            if not key:
                buf = bos
            elif key == onceki_anahtar:
                buf = onceki
            else:
                buf = img.tobytes()
            onceki_anahtar, onceki = key, buf
            proc.stdin.write(buf)
            if i % int(fps_out * 5) == 0:
                print(f"  {t:5.1f} / {sure:.1f} sn", flush=True)
        proc.stdin.close()
    except BrokenPipeError:
        pass
    rc = proc.wait()
    if rc != 0:
        sys.exit("HATA: ffmpeg render başarısız oldu (yukarıdaki mesaja bakın).")
    print("TAMAM:", cikti)


if __name__ == "__main__":
    main()
