#!/usr/bin/env python3
"""kelimeler.json -> parcalar.json
Kelimeleri ekranda tek satıra sığan 1-3 kelimelik parçalara böler ve her parçada
anlamca en güçlü kelimeyi vurgu olarak işaretler (Claude sonra elle düzeltebilir).

Kullanım:
  python3 parcala.py --kelimeler kelimeler.json --cikti parcalar.json [--video girdi.mp4]
        [--sans font.ttf --vurgu font.ttf] [--noktalama koru]
"""
import argparse, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import VARSAYILAN_SANS, VARSAYILAN_VURGU, oku_json, video_bilgisi, yaz_json  # noqa: E402
from PIL import ImageFont  # noqa: E402

DURAK = set("""
ve ile ama fakat ki de da bu şu o bir için gibi çok daha en her hiç ne mi mı mu mü ya yani ise eğer
ben sen biz siz onlar bana sana beni seni bunu şunu onu bunlar şunlar şey olan oldu olur var yok
diye kadar sonra önce ardından hala hâlâ sadece direkt bile artık hem veya hatta zaten şimdi burada orada nasıl neden niye hangi
the a an and or but of to in on at for with is are was were be been it this that you i we they my your
so just very really then than as by from not do does did have has had will can
""".split())


def temiz(w):
    return re.sub(r"[^\wçğıöşüâîûÇĞİÖŞÜÂÎÛ'’]", "", w).lower()


def harf_say(w):
    return len(re.sub(r"[^\wçğıöşüâîûÇĞİÖŞÜÂÎÛ]", "", w))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kelimeler", required=True)
    ap.add_argument("--cikti", default="parcalar.json")
    ap.add_argument("--video", default=None, help="genişliği ölçmek için (yoksa 1080x1920 varsayılır)")
    ap.add_argument("--sans", default=VARSAYILAN_SANS)
    ap.add_argument("--vurgu", default=VARSAYILAN_VURGU)
    ap.add_argument("--sans-boyut", type=float, default=1.0)
    ap.add_argument("--vurgu-boyut", type=float, default=1.0)
    ap.add_argument("--max-kelime", type=int, default=3)
    ap.add_argument("--noktalama", default="sade", help="sade: . , ; : kaldırılır (? ! kalır) / koru")
    a = ap.parse_args()

    d = oku_json(a.kelimeler)
    words = d["words"] if isinstance(d, dict) else d
    words = [dict(w) for w in words if str(w.get("w", "")).strip()]
    if not words:
        sys.exit("HATA: kelime yok.")
    W, H = 1080, 1920
    if a.video:
        info = video_bilgisi(a.video)
        W, H = info["w"], info["h"]
    olcek = min(W, H) / 1080.0
    f_s = ImageFont.truetype(a.sans, max(12, int(78 * olcek * a.sans_boyut)))
    f_v = ImageFont.truetype(a.vurgu, max(14, int(104 * olcek * a.vurgu_boyut)))
    max_w = W * 0.80
    bosluk = 18 * olcek * a.sans_boyut

    def gorunen(w):
        t = w["w"].strip()
        if a.noktalama == "sade":
            t = re.sub(r"[.,;:]+$", "", t)
            t = re.sub(r"^[,;:]+", "", t)
        return t or w["w"].strip()

    def genislik(grup, vurgu_i=None):
        top = 0.0
        for i, w in enumerate(grup):
            f = f_v if i == vurgu_i else f_s
            top += f.getlength(gorunen(w))
        return top + bosluk * (len(grup) - 1)

    chunks, cur = [], []
    for i, w in enumerate(words):
        if cur:
            aday = cur + [w]
            uzun = max(range(len(aday)), key=lambda j: harf_say(aday[j]["w"]))
            if len(aday) > a.max_kelime or genislik(aday, uzun) > max_w:
                chunks.append(cur)
                cur = []
        cur.append(w)
        son = w["w"].strip()
        bosluk_sn = (words[i + 1]["s"] - w["e"]) if i + 1 < len(words) else 9
        if re.search(r"[.!?…]$", son) or bosluk_sn > 0.5 or re.search(r"[,;:]$", son):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)

    def puan(w):
        t = temiz(w["w"])
        if t in DURAK or harf_say(w["w"]) < 4:
            return None
        p = harf_say(w["w"])
        if re.search(r"(yor|yorum|yoruz|yorsun|mak|mek|acak|ecek|acağım|eceğim|dım|dim|dum|düm|tım|tim|tum|tüm|mış|miş|muş|müş|ayım|eyim|ım|im)$", t):
            p -= 4   # fiil çekimleri genelde zayıf vurgu
        if re.search(r"(dığ|diğ|duğ|düğ|tığ|tiğ|tuğ|tüğ)|(ması|mesi|masını|mesini|maya|meye)$", t):
            p -= 4   # 'yaptığımı', 'görünmesini' gibi fiilimsiler
        if re.search(r"\d", t):
            p += 4   # sayılar güçlü vurgu
        return p
    enler = []
    for grup in chunks:
        ad = [(puan(w), j) for j, w in enumerate(grup) if puan(w) is not None]
        enler.append(max(ad) if ad else None)
    gecerli = sorted(e[0] for e in enler if e)
    esik = gecerli[len(gecerli) // 2] if gecerli else 99   # parçaların yaklaşık yarısı vurgulu
    out = []
    onceki_vurgu = False
    for grup, en in zip(chunks, enler):
        vi = None
        if en and (en[0] > esik or (en[0] == esik and not onceki_vurgu)):
            vi = en[1]
        onceki_vurgu = vi is not None
        # vurgulu hâliyle sığmıyorsa ikiye böl
        parcalar = [grup]
        if genislik(grup, vi) > max_w and len(grup) > 1:
            k = min(range(1, len(grup)), key=lambda k: max(genislik(grup[:k], vi if vi is not None and vi < k else None),
                                                          genislik(grup[k:], vi - k if vi is not None and vi >= k else None)))
            parcalar = [grup[:k], grup[k:]]
        for p in parcalar:
            out.append({"words": [{"w": gorunen(w), "s": w["s"], "e": w["e"],
                                   "vurgu": bool(vi is not None and w is grup[vi])} for w in p]})
    yaz_json(a.cikti, {"chunks": out})
    print(f"TAMAM: {len(out)} parça -> {a.cikti}")
    for c in out:
        print(f"  {c['words'][0]['s']:6.2f}  " + " ".join(("*" + w["w"] + "*") if w["vurgu"] else w["w"] for w in c["words"]))


if __name__ == "__main__":
    main()
