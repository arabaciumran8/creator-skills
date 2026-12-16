---
name: reels-altyazi
description: Dikey (Reels/TikTok/Shorts) ya da yatay bir konuşma videosuna kelime kelime aşağıdan yukarı "pop-up" ile çıkan, iki fontlu, vurgu kelimesi renkli ve parlak (glow + isteğe bağlı gradyan) premium altyazı ekler. Kullanıcı bir video verip "altyazı ekle", "Reels altyazısı yap", "kelime kelime altyazı", "vurgulu altyazı" dediğinde kullan.
---

# Reels Altyazı (vurgulu pop-up altyazı)

Bu skill konuşmalı bir videoya şu stilde altyazı yakar:

- Ekranda tek seferde 1-3 kelimelik kısa parçalar, tek satır.
- Düz kelimeler: kalın, okunaklı sans font (varsayılan **Outfit Bold**), beyaz, yumuşak gölgeli.
- Vurgu kelimesi (parça başına en fazla bir): karakterli italik serif (varsayılan **Fraunces ExtraBold Italic**), daha büyük, seçilen renkte, ışıltılı (glow), isteğe bağlı gradyanlı.
- Motion (değiştirme): her kelime konuşulduğu anda aşağıdan yukarı yaylanarak büyüyüp belirir; parça bitince hafifçe yukarı kayarak söner.
- Varsayılan konum: Reels güvenli alanı içinde, alt bölüm (ekranın yaklaşık %72'si). Yazılar sağdaki butonlara ve alttaki açıklama alanına girmez.

Her şey yerelde Python + ffmpeg ile çalışır. Ücretli API yok.

## Klasör

```
reels-altyazi/
  SKILL.md
  scripts/ortam_kontrol.py   # gerekli paketleri kontrol eder / kurar
  scripts/transkript.py      # video -> kelimeler.json (kelime zamanlı)
  scripts/parcala.py         # kelimeler.json -> parcalar.json (parçalar + vurgular)
  scripts/render.py          # parcalar.json + video -> altyazılı mp4 (ve önizleme kareleri)
  scripts/font_indir.py      # Google Fonts'tan font indirir
  scripts/ortak.py           # ortak yardımcılar, renk paletleri
  fonts/                     # varsayılan fontlar (OFL lisanslı)
  referans/stil.md           # paletler, font eşleştirme önerileri
```

Aşağıda `SK` bu klasörün yolu demektir (ör. `/mnt/skills/user/reels-altyazi` ya da `~/.claude/skills/reels-altyazi`). Önce gerçek yolu bul: `find / -name render.py -path "*reels-altyazi*" 2>/dev/null | head -1`. Çıktı dosyalarını kullanıcının göreceği çıktı klasörüne yaz (claude.ai'de `/mnt/user-data/outputs/`). Kullanıcının orijinal videosunun üstüne asla yazma; çıktıya yeni isim ver.

## Adım 1: Videoyu al ve kullanıcıya seçenekleri sor

Video yoksa iste. Video gelince, işe başlamadan önce **tek mesajda** şunları sor (AskUserQuestion aracı varsa onu kullan, yoksa numaralı kısa bir liste yaz):

1. **Vurgu rengi ne olsun?** Mavi, turuncu, mor, ya da diğer: pembe, yeşil, kırmızı, sarı, altın, turkuaz veya kendi renk kodu (ör. `#00C2FF`).
2. **Vurgu kelimelerinde gradyan (renk geçişi) olsun mu?** Evet: renk açıktan koyuya geçen, metalik/parlak görünüm. Hayır: tek düz renk (yine glow'lu).
3. **Fontlar:** Varsayılan ikili Outfit Bold (düz) + Fraunces ExtraBold Italic (vurgu). Farklı iki font eşleştirmek isterse font adlarını yazsın ya da .ttf/.otf dosyalarını yüklesin.

Konumu sormana gerek yok; varsayılan alt bölümdür. Kullanıcı "ortada olsun", "yukarıda olsun" derse `--konum orta` / `--konum ust` kullan.

Kullanıcı "fark etmez", "sen seç" derse: turuncu + gradyan evet + varsayılan fontlar.

### Farklı font isterse

- Google Fonts'ta olan bir aile için indir:
  `python3 SK/scripts/font_indir.py --aile "Playfair Display" --kalinlik 800 --italik evet --klasor fontlar`
  Son satır indirilen dosyanın yoludur. İstenen kalınlık yoksa script en yakınını indirir ve `NOT:` satırında söyler; bunu kullanıcıya ilet. Hiç indirilemezse (aile adı yanlış ya da internet yok) kullanıcıdan .ttf/.otf dosyasını iste.
- Kullanıcı sadece bir font verdiyse ya da "uyumlu bir eşi sen seç" dediyse, `referans/stil.md` içindeki eşleştirme kurallarına göre öbürünü sen seç ve neden seçtiğini bir cümleyle söyle.
- Kural: **düz font** kalın, sade, okunaklı bir sans (600-800). **Vurgu fontu** onunla kontrast yapan karakterli bir serif ya da display, tercihen italik ve kalın. İki sans ya da iki el yazısı fontu eşleştirme.
- Türkçe karakterler (ç ğ ı İ ö ş ü) fontta yoksa `render.py` hata verip eksik harfleri yazar. O zaman başka font seç ya da kullanıcıya söyle.
- Yeni font boyut olarak farklı görünüyorsa `--sans-boyut` / `--vurgu-boyut` çarpanlarıyla dengele (ör. 0.9 ya da 1.1). Aynı çarpanları `parcala.py`'ye de ver.

## Adım 2: Ortamı kontrol et

```
python3 SK/scripts/ortam_kontrol.py
```

"SONUÇ: HAZIR" görmelisin. Pillow, fontTools ve ffmpeg eksikse script pip ile kurmayı dener (sistemde ffmpeg yoksa `imageio-ffmpeg` kurulur). Kurulamıyorsa hatayı kullanıcıya açıkça söyle.

## Adım 3: Konuşmayı yazıya dök

```
python3 SK/scripts/transkript.py --video GIRDI.mp4 --cikti kelimeler.json --dil tr
```

- Dil Türkçe değilse `--dil en` vb. ver; emin değilsen `--dil`'i boş bırak.
- Script sırayla faster-whisper, openai-whisper ve Whisper-turbo ONNX'i dener. İlk çalıştırmada model indirir (birkaç yüz MB, birkaç dakika). Sonda tanınan metni `METİN:` satırında yazar.
- **Hiçbiri çalışmazsa** (internet kapalı vb.) script 2 koduyla çıkar. Kullanıcıdan videoda söylediklerinin düz metnini iste, bir .txt'ye yaz ve şunu çalıştır:
  `python3 SK/scripts/transkript.py --video GIRDI.mp4 --cikti kelimeler.json --metin konusma.txt`
  Bu yolda zamanlar ses dalgasından tahmin edilir; kullanıcıya zamanlamanın yaklaşık olduğunu söyle.

**Metni düzelt (önemli):** `kelimeler.json`'u oku. Konuşma tanıma özellikle marka ve özel isimleri yanlış duyar ("Claude" yerine "Cloud", "Reels" yerine "Riyıls" gibi). Bağlama göre yanlış kelimeleri düzelt. **Sadece `"w"` alanını değiştir, `"s"`/`"e"` zamanlarına dokunma.** Bir kelimeyi ikiye bölmen gerekirse süresini ikiye paylaştır. Emin olmadığın bir özel isim varsa kullanıcıya sor.

## Adım 4: Parçalara böl ve vurguları seç

```
python3 SK/scripts/parcala.py --kelimeler kelimeler.json --cikti parcalar.json --video GIRDI.mp4 [--sans F1 --vurgu F2]
```

Script parçaları ve otomatik vurguları listeler (vurgu `*böyle*` görünür). Listeyi oku ve `parcalar.json`'da gerekirse `"vurgu"` değerlerini düzelt:

- Vurgu anlamca en güçlü kelimeye gider: ana isim, sonuç, sayı, marka, duygu kelimesi. "ve, bu, çok, bir" gibi dolgu kelimelere ve zayıf fiil çekimlerine gitmez.
- Parça başına en fazla **bir** vurgu. Parçaların yaklaşık %40-60'ı vurgulu olsun; her parçayı vurgulamak etkiyi öldürür.
- Arka arkaya üç dört parçanın hepsi vurgulu ya da hepsi vurgusuz olmasın.
- Kelime, parça ya da zaman eklemek/silmek gerekirse JSON yapısını koru: `{"chunks":[{"words":[{"w","s","e","vurgu"}]}]}`. Bir vurgu eklediğin parçanın tek satıra sığdığından emin olmak için önizlemeye bak.

## Adım 5: Önizleme karelerine bak

Tam render'dan önce 3-5 karakteristik anı (vurgulu, uzun parçalı, başta ve sonda) önizle:

```
python3 SK/scripts/render.py --video GIRDI.mp4 --parcalar parcalar.json --renk mavi --gradyan evet \
    [--sans F1 --vurgu F2] --kareler 2.5,7.1,12.4 --kare-klasoru onizleme
```

Oluşan JPG karelerini **kendin aç ve bak**. Kontrol et:

- Yazı kişinin yüzünü ya da videodaki önemli bir şeyi (ürün, ekrandaki yazı) kapatıyor mu? Kapatıyorsa `--konum` ile kaydır (ör. `--konum 0.8` daha aşağı, `--konum 0.6` daha yukarı; değer yazının dikey merkezinin ekran yüksekliğine oranıdır).
- Yazılar ekran kenarına değmeden ortada mı, tek satır mı?
- Vurgu kelimesi renkli, düz kelimeler beyaz mı? Türkçe karakterler düzgün mü?

Sorun varsa düzelt ve tekrar önizle. Kullanıcıya en iyi bir iki kareyi gösterebilirsin.

## Adım 6: Tam render

```
python3 SK/scripts/render.py --video GIRDI.mp4 --parcalar parcalar.json --cikti GIRDI_altyazili.mp4 \
    --renk mavi --gradyan evet [--sans F1 --vurgu F2] [--konum alt]
```

- Ses ve görüntü korunur, altyazı üstüne yakılır (H.264 + AAC, kalite `--crf 18`). Video çözünürlüğü ve fps aynı kalır.
- Süre: 30 sn'lik 1080x1920 bir video için yaklaşık 1-3 dakika. Uzun videolarda kullanıcıya bekleme süresini önceden söyle.
- Bittiğinde çıktıyı kullanıcıya ver, ve kısaca hangi renk/gradyan/fontların kullanıldığını yaz.

## Adım 7: Teslim ederken söyle

- Hangi transkript yolunun kullanıldığını. Yedek yollarda (ONNX ya da `--metin`) kelime zamanlarının yaklaşık olduğunu ve birkaç yerde yazının sesten biraz önce/sonra gelebileceğini.
- Düzelttiğin ya da emin olamadığın kelimeleri.
- Değişiklik isterse (renk, vurgu kelimesi, konum, font) sadece `parcalar.json`'u düzenleyip Adım 5-6'yı tekrar çalıştırman yeterli; transkripti yeniden yapmana gerek yok.

## Sık sorunlar

| Sorun | Çözüm |
| --- | --- |
| `pip` kuramıyor / internet yok | Ortamda paket kurulamıyorsa kullanıcıya söyle; Claude'un ayarlarında kod çalıştırma (Code execution) ve ağ erişimi açık olmalı. |
| Model indirilemiyor | `--metin` yedek yolunu kullan (Adım 3). |
| Font Türkçe harfleri göstermiyor | `render.py` eksik harfleri yazar. Başka font seç. |
| Yazı yüze geliyor | `--konum` değerini büyüt (aşağı al) ya da `--sans-boyut 0.9 --vurgu-boyut 0.9`. |
| Uzun bir kelime ekrana sığmıyor | `parcala.py`'yi `--max-kelime 2` ile çalıştır ya da boyut çarpanlarını küçült. |
| Video yan dönmüş çıktı | Telefon videolarındaki döndürme bilgisi otomatik okunur; yine de yanlışsa kullanıcıya söyle, videoyu önce doğru yöne çevir. |
| Dosya çok büyük | `--crf 22` ile tekrar render et. |
