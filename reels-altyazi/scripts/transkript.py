#!/usr/bin/env python3
"""Videodaki konuşmayı kelime kelime zamanlı yazıya döker -> kelimeler.json

Sıra:
  1) faster-whisper (kelime zaman damgalı, önerilen; modeli Hugging Face'ten indirir)
  2) openai-whisper (kuruluysa)
  3) Whisper-turbo ONNX (GitHub'dan indirir; metin doğru, kelime zamanları yaklaşık)
  4) --metin verilirse: konuşma metnini ses dalgasına göre yaklaşık zamanlar (yedek yol)

Kullanım:
  python3 transkript.py --video girdi.mp4 --cikti kelimeler.json [--dil tr] [--model small]
  python3 transkript.py --video girdi.mp4 --cikti kelimeler.json --metin konusma.txt   (yedek yol)
"""
import argparse, os, re, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ortak import ffmpeg_yolu, yaz_json  # noqa: E402


def ses_cikar(video, wav):
    ff = ffmpeg_yolu()
    r = subprocess.run([ff, "-v", "error", "-y", "-i", video, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav],
                       capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(wav):
        sys.exit("HATA: videodan ses çıkarılamadı. Videoda ses var mı?\n" + r.stderr[-500:])


def faster_whisper_ile(wav, dil, model_adi):
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "faster-whisper"], check=False)
        from faster_whisper import WhisperModel  # type: ignore
    model = WhisperModel(model_adi, device="cpu", compute_type="int8")
    segs, info = model.transcribe(wav, language=dil, word_timestamps=True, vad_filter=False, beam_size=5)
    out = []
    for seg in segs:
        for w in (seg.words or []):
            t = w.word.strip()
            if t:
                out.append({"w": t, "s": round(float(w.start), 3), "e": round(float(w.end), 3)})
    return out, getattr(info, "language", dil)


def openai_whisper_ile(wav, dil, model_adi):
    import whisper  # type: ignore  (sadece kuruluysa)
    m = whisper.load_model(model_adi)
    r = m.transcribe(wav, language=dil, word_timestamps=True)
    out = []
    for seg in r.get("segments", []):
        for w in seg.get("words", []):
            t = w["word"].strip()
            if t:
                out.append({"w": t, "s": round(float(w["start"]), 3), "e": round(float(w["end"]), 3)})
    return out, r.get("language", dil)


def hece(w):
    w = re.sub(r"[^\wçğıöşüâîûÇĞİÖŞÜÂÎÛ]", "", w)
    rakam = len(re.findall(r"\d", w))
    sesli = len(re.findall(r"[aeıioöuüâîûAEIİOÖUÜÂÎÛ]", w))
    return max(1, int(round(sesli + rakam * 1.6)))


def wav_oku(wav):
    import numpy as np
    import wave
    with wave.open(wav) as f:
        sr, n = f.getframerate(), f.getnframes()
        x = np.frombuffer(f.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    return x, sr


def konusma_bolgeleri(x, sr):
    """10 ms'lik enerji zarfından konuşulan bölgeleri (saniye) bulur."""
    import numpy as np
    hop = sr // 100
    n = len(x) // hop
    if n == 0:
        return [], np.zeros(0)
    env = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1))
    db = 20 * np.log10(env + 1e-5)
    tepe = np.percentile(db, 98)
    m = list(db > tepe - 30)

    def duzelt(deger, uz):
        i = 0
        while i < len(m):
            if m[i] == deger:
                j = i
                while j < len(m) and m[j] == deger:
                    j += 1
                if j - i < uz and i > 0 and j < len(m):
                    for k in range(i, j):
                        m[k] = not deger
                i = j
            else:
                i += 1
    duzelt(False, 15)
    duzelt(True, 8)
    b, i = [], 0
    while i < len(m):
        if m[i]:
            j = i
            while j < len(m) and m[j]:
                j += 1
            b.append((i / 100, j / 100))
            i = j
        else:
            i += 1
    return b, db


def _dagit(bolgeler, kelimeler, t0, t1):
    """[t0, t1] aralığındaki konuşma bölgelerine kelimeleri hece oranıyla yayar."""
    reg = [(max(a, t0), min(b, t1)) for a, b in bolgeler if b > t0 and a < t1]
    reg = [(a, b) for a, b in reg if b - a > 0.005] or [(t0, max(t1, t0 + 0.05))]
    toplam = sum(b - a for a, b in reg)
    ag = [hece(k) for k in kelimeler]
    T = float(sum(ag)) or 1.0

    def zaman(pay):
        kalan = pay * toplam
        for a, b in reg:
            if kalan <= b - a + 1e-9:
                return a + kalan
            kalan -= b - a
        return reg[-1][1]
    out, acc = [], 0
    for k, g in zip(kelimeler, ag):
        out.append([k, zaman(acc / T), zaman((acc + g) / T)])
        acc += g
    return out


def diplar(db, esik=32):
    """Kısa da olsa derin sessizliklerin bittiği anlar (saniye): cümle başı adayları."""
    if len(db) == 0:
        return []
    import numpy as np
    tepe = np.percentile(db, 98)
    low = db < tepe - esik
    out, i = [], 0
    while i < len(low):
        if low[i]:
            j = i
            while j < len(low) and low[j]:
                j += 1
            if j - i >= 3:
                out.append((j / 100, float(db[i:j].min())))
            i = j
        else:
            i += 1
    return out


def zamanla(bolgeler, kelimeler, ofset=0.0, baslar=None):
    """Kelimeleri konuşulan bölgelere hece sayısına göre dağıtır; cümle/virgül başlarını
    en yakın konuşma başlangıcına sabitler (yaklaşık zaman)."""
    if not bolgeler or not kelimeler:
        return []
    ilk = _dagit(bolgeler, kelimeler, bolgeler[0][0], bolgeler[-1][1])
    adaylar = [(a, -999.0) for a, _ in bolgeler] + list(baslar or [])
    capa = {0: bolgeler[0][0]}
    for i in range(1, len(kelimeler)):
        onceki = kelimeler[i - 1]
        if not re.search(r"[.!?…,;:]$", onceki):
            continue
        tahmin = ilk[i][1]
        yakin = [(t, d) for t, d in adaylar if abs(t - tahmin) < 0.6 and t > max(capa.values()) + 0.1]
        if not yakin:
            continue
        if re.search(r"[.!?…]$", onceki):   # cümle sonu: en derin sessizlik
            t = min(yakin, key=lambda x: (x[1], abs(x[0] - tahmin)))[0]
        else:                                # virgül: en yakın sessizlik
            t = min(yakin, key=lambda x: abs(x[0] - tahmin))[0]
        capa[i] = t
    sira = sorted(capa.items()) + [(len(kelimeler), bolgeler[-1][1])]
    out = []
    for (ia, ta), (ib, tb) in zip(sira, sira[1:]):
        for k, s_, e_ in _dagit(bolgeler, kelimeler[ia:ib], ta, tb):
            out.append({"w": k, "s": round(s_ + ofset, 3), "e": round(e_ + ofset, 3)})
    return out


def metinden_tahmin(wav, metin):
    x, sr = wav_oku(wav)
    b, db = konusma_bolgeleri(x, sr)
    if not b:
        sys.exit("HATA: seste konuşma bulunamadı.")
    return zamanla(b, metin.split(), baslar=diplar(db))


def parcalara_bol(bolgeler, db, max_sn=18.0):
    """Konuşma bölgelerini <= max_sn parçalara gruplar; çok uzun kesintisiz konuşmayı
    en sessiz anından böler (Whisper 30 sn'den uzun parçayı keser)."""
    kisa = []
    for a, b in bolgeler:
        while b - a > max_sn:
            i0, i1 = int((a + max_sn * 0.5) * 100), int((a + max_sn) * 100)
            seg = db[i0:i1]
            k = (i0 + int(seg.argmin())) / 100 if len(seg) else a + max_sn
            kisa.append((a, k))
            a = k
        kisa.append((a, b))
    gruplar, cur = [], []
    for a, b in kisa:
        if cur and b - cur[0][0] > max_sn:
            gruplar.append(cur)
            cur = []
        cur.append((a, b))
    if cur:
        gruplar.append(cur)
    return gruplar


MODEL_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-turbo.tar.bz2"


def sherpa_ile(wav, dil, _model_adi):
    """faster-whisper modeli indirilemezse: GitHub'dan Whisper-turbo (ONNX) ile metin + yaklaşık zaman."""
    import numpy as np
    try:
        import sherpa_onnx  # type: ignore
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "sherpa-onnx", "numpy"], check=False)
        import sherpa_onnx  # type: ignore
    cache = os.path.join(os.path.expanduser("~"), ".cache", "reels-altyazi")
    d = os.path.join(cache, "sherpa-onnx-whisper-turbo")
    enc, dec, tok = (os.path.join(d, f) for f in ("turbo-encoder.int8.onnx", "turbo-decoder.int8.onnx", "turbo-tokens.txt"))
    if not all(os.path.exists(f) for f in (enc, dec, tok)):
        import tarfile, urllib.request
        os.makedirs(cache, exist_ok=True)
        arsiv = os.path.join(cache, "turbo.tar.bz2")
        print("Whisper-turbo modeli indiriliyor (~560 MB, bir kez)...", flush=True)
        urllib.request.urlretrieve(MODEL_URL, arsiv)
        with tarfile.open(arsiv) as t:
            uye = [m for m in t.getmembers() if m.name.endswith((".int8.onnx", "tokens.txt"))]
            try:
                t.extractall(cache, members=uye, filter="data")
            except TypeError:  # eski Python
                t.extractall(cache, members=uye)
        os.remove(arsiv)
    rec = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=enc, decoder=dec, tokens=tok,
                                                     language=dil or "", task="transcribe", num_threads=4)
    x, sr = wav_oku(wav)
    bolgeler, db = konusma_bolgeleri(x, sr)
    out = []
    dip = diplar(db)
    for grup in parcalara_bol(bolgeler, db):
        a0, b0 = max(0.0, grup[0][0] - 0.15), min(len(x) / sr, grup[-1][1] + 0.15)
        parca = x[int(a0 * sr):int(b0 * sr)]
        parca = np.concatenate([parca, np.zeros(int(6 * sr), dtype=np.float32)])  # kesilmeyi önler
        st = rec.create_stream()
        st.accept_waveform(sr, parca)
        rec.decode_stream(st)
        metin = st.result.text.strip()
        if metin:
            yerel = [(a - a0, b - a0) for a, b in grup]
            out += zamanla(yerel, metin.split(), ofset=a0,
                           baslar=[(t - a0, d) for t, d in dip if a0 <= t <= b0])
    return out, dil or "otomatik"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--cikti", default="kelimeler.json")
    ap.add_argument("--dil", default=None, help="tr, en ... (boş = otomatik)")
    ap.add_argument("--model", default="small", help="tiny / base / small / medium / large-v3")
    ap.add_argument("--metin", default=None, help="yedek yol: konuşmanın düz metni (.txt)")
    a = ap.parse_args()
    if not os.path.exists(a.video):
        sys.exit(f"HATA: video yok: {a.video}")
    tmp = tempfile.mkdtemp()
    wav = os.path.join(tmp, "ses.wav")
    ses_cikar(a.video, wav)

    if a.metin:
        with open(a.metin, encoding="utf-8") as f:
            words = metinden_tahmin(wav, f.read())
        yaz_json(a.cikti, {"kaynak": "metin-tahmini", "words": words})
        print(f"TAMAM (yaklaşık zamanlar): {len(words)} kelime -> {a.cikti}")
        return

    hatalar = []
    for ad, fn in (("faster-whisper", faster_whisper_ile), ("openai-whisper", openai_whisper_ile),
                  ("whisper-turbo (yaklaşık zaman)", sherpa_ile)):
        try:
            words, dil = fn(wav, a.dil, a.model)
            if words:
                yaz_json(a.cikti, {"kaynak": ad, "dil": dil, "words": words})
                print(f"TAMAM ({ad}, dil={dil}): {len(words)} kelime -> {a.cikti}")
                print("METİN:", " ".join(w["w"] for w in words))
                return
            hatalar.append(f"{ad}: kelime çıkmadı")
        except Exception as e:  # model indirilemedi, paket yok vb.
            hatalar.append(f"{ad}: {type(e).__name__}: {str(e)[:200]}")
    print("TRANSKRİPT ALINAMADI:\n  " + "\n  ".join(hatalar))
    print("YEDEK YOL: kullanıcıdan videoda söylenen metni isteyin, bir .txt dosyasına yazın ve\n"
          "  python3 transkript.py --video ... --cikti kelimeler.json --metin konusma.txt\n"
          "komutuyla yaklaşık zamanlarla devam edin.")
    sys.exit(2)


if __name__ == "__main__":
    main()
