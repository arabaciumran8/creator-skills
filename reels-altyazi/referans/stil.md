# Stil notları

## Renk paletleri (`--renk`)

| Ad | Gradyan (üstten alta) | Düz renk |
| --- | --- | --- |
| turuncu | #FFF3C4 → #FFC94A → #FF8A1F → #C9480C | #FFA62B |
| altin | #FFF6D5 → #FFD86B → #F5A623 → #9C5A08 | #FFC845 |
| mavi | #E6FBFF → #7FE3FF → #2AA8FF → #1456D6 | #3FB6FF |
| mor | #F6E8FF → #C99BFF → #9A5CFF → #5B21C9 | #A874FF |
| pembe | #FFE6F2 → #FF8CC6 → #FF3D8B → #C2185B | #FF5FA2 |
| yesil | #EFFFE6 → #9BF27A → #3FCF5A → #11823B | #4FE07F |
| kirmizi | #FFE5E0 → #FF8A7A → #FF3B30 → #B3140B | #FF4D40 |
| sari | #FFFDE0 → #FFF06A → #FFD21F → #C99700 | #FFE03A |
| turkuaz | #E0FFFB → #7DF5E6 → #1FD1C1 → #0B8A85 | #33E0D0 |

İngilizce adlar da çalışır (blue, orange, purple, pink, green, red, yellow, gold, teal, turquoise).
Kendi rengi: `--renk "#00C2FF"`. Script bu renkten otomatik gradyan ve glow türetir.
Tam değerler `scripts/ortak.py` içindeki `PALETLER` sözlüğündedir.

Renk seçerken: videoda baskın renk varsa (kıyafet, arka plan) onunla çatışmayan, ten renginden ayrışan bir renk iyi görünür. Sıcak tonlu videolarda mavi/turkuaz, soğuk tonlularda turuncu/altın öne çıkar.

## Font eşleştirme

Düz font = iş atı (okunaklı, kalın sans). Vurgu fontu = karakter (italik serif/display). Aradaki kontrast stili verir.

İyi çalışan ikililer (hepsi Google Fonts, Türkçe karakter destekli):

| Düz (sans, 700) | Vurgu (italik, 700-800) | His |
| --- | --- | --- |
| Outfit | Fraunces (varsayılan) | modern + sıcak, premium |
| Montserrat | Playfair Display | klasik lüks, moda |
| Inter | Lora (700 italik) | minimal, editoryal |
| Poppins | DM Serif Display (sadece 400 var, yine de kalın görünür) | samimi, enerjik |
| Manrope | Cormorant Garamond | zarif, ince |
| Plus Jakarta Sans | Libre Caslon Text | kurumsal, güven |
| Sora | Bodoni Moda | yüksek kontrast, dergi |

Kurallar:
- İki sans ya da iki serif yan yana koyma; kontrast kaybolur.
- Vurgu fontu ince (300-400) olursa küçük ekranda kaybolur; en az 600 kullan.
- El yazısı (script) fontlar vurgu için olur ama okunaklılığı mutlaka önizlemede kontrol et.
- Fontu indirdikten sonra önizleme karesinde Türkçe karakterlere bak.
- Kullanıcı kendi markasının fontunu verirse onu düz font yap, eşini bu tablodan seç.

## Motion (sabit, değiştirme)

- Kelime girişi: konuşulduğu anda aşağıdan 46 px (1080 genişlik için) yukarı, %80'den %100'e büyüyerek, yay (spring) eğrisiyle; opaklık 0.1 sn'de dolar.
- Parça çıkışı: son 0.12 sn'de 18 px yukarı kayıp söner.
- Vurgu kelimesi düz kelimelerden yaklaşık %33 büyük.
- Parça ekranda en fazla konuşma bitişinden 0.6 sn sonrasına kadar kalır, sonraki parça başlayınca biter.
