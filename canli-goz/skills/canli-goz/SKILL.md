---
name: canli-goz
description: Windows bilgisayarda bir uygulamayı kullanarak iş yapmak gerektiğinde kullan — "Not Defteri'ni aç", "şu programda şuna tıkla", "hesap makinesinde hesapla", "ekranda ne var", "bilgisayarımda şunu yap", "pencereyi kapat", "formu doldur". canli-goz MCP araçlarıyla ekranı izleyerek, az turla ve hızlı çalışmanın kurallarını verir.
---

# Canlı göz ile bilgisayar kullanma

canli-goz sunucusu ekranı saniyede ~10 kare izler ve son 30 saniyeyi tutar. Asıl gücü `yap` aracı:
adımları sen bir kerede gönderirsin, refleks programı her adımı uygularken ekranı izler, beklenen
olur olmaz bir sonrakine geçer, beklenmedik bir şey olursa durur. Her tur yaklaşık 2 sn sürdüğü için
**tur sayısı = süre**. Ölçümlerde en hızlı yol 2 turdu: bir `yap` + cevap.

## Kurallar
1. **Ekranı biliyorsan doğrudan `yap` çağır.** Bilmiyorsan önce bir kez `ekran_durumu` (yazı olarak
   pencere, odak ve tıklanabilir öğeler; koordinatlarıyla). Resim gerekirse `goruntu: true`.
2. **İşin tamamını tek `yap` çağrısında gönder.** Program açma, yazma, tıklama ve kapatma aynı listede olabilir.
3. **Her adıma bir `bekle` koy.** Bu, adımın olduğunu kanıtlar ve gereksiz beklemeyi önler:
   - program açınca: `{"tur": "pencere", "deger": "<başlıkta geçen>"}`
   - pencere kapanınca: `{"tur": "pencere_degil", "deger": "..."}`
   - düğme/öğe belirince: `{"tur": "oge", "deger": "<öğe adı>"}`
   - yazı görününce (OCR, ~0,5 sn): `{"tur": "yazi", "deger": "..."}` — sayılarda nokta/virgül/boşluk
     önemsiz ("1000" = "1.000"); alt metin araması olduğu için "100", "1000" içinde de bulunur.
   - sayfa yüklenince: `{"tur": "sakin", "ms": 400}`
   Öğe adını tahmin etme; bilmiyorsan `sakin` ya da `degisim` kullan. Yanlış ad 3–6 sn kaybettirir.
4. **Öğe adı biliniyorsa `oge_tikla`** (koordinattan güvenilir). Uygulamaların dili Türkçe olabilir:
   "Kaydet", "Kaydetme", "İptal", "Tamam", "Kapat".
5. Klavye çoğu zaman tıklamadan hızlıdır: `tus` ile "ctrl+s", "alt+f4", "enter"; `yaz` ile metin.
6. **Ekrandan bir şey okuman gerekiyorsa** `yap`'ın döndürdüğü son kareye bak; yazı küçükse
   `bolge` ile o bölgeyi tam çözünürlükte oku. Okuyacağın pencereyi aynı `yap` içinde KAPATMA:
   önce oku, kapatmayı sonraki çağrıda yap (yoksa yeniden açmak gerekir).
7. **Geri alınamaz adımlara `onay` koy** (gönder, sil, satın al, paylaş, ödeme): kullanıcıya pencere
   açılır, "Hayır" derse iş durur. Bunu atlama. Cevap 60 sn içinde gelmezse HAYIR sayılır ve adım
   yapılmaz ("onay ... gelmedi" görürsen kullanıcı başında değildir; tekrar sorma, durumu bildir).
   Gerekirse adımda `"onay_sure": 120` ile süreyi değiştir.
8. Kullanıcı fareyi oynatır ya da Esc'e basarsa her şey durur. "kullanıcı fareyi aldı" görürsen
   tekrar deneme; kullanıcıya sor.

## Koordinatlar
Resimlerdeki ve öğe listesindeki koordinatlar GÖRÜNTÜ koordinatıdır (ekran 1280 genişliğe
küçültülmüş). `tikla` ve `kaydir` aynı koordinatları alır. Resimlerde kırmızı kutu değişen yeri,
sarı halka fare imlecini gösterir.

## Örnek (tek çağrı)
```json
{"adimlar": [
  {"eylem": "ac", "hedef": "notepad.exe", "bekle": {"tur": "pencere", "deger": "Not Defteri"}},
  {"eylem": "yaz", "metin": "Merhaba", "bekle": {"tur": "yazi", "deger": "Merhaba"}},
  {"eylem": "tus", "kombinasyon": "alt+f4", "bekle": {"tur": "oge", "deger": "Kaydetme"}},
  {"eylem": "oge_tikla", "ad": "Kaydetme", "bekle": {"tur": "pencere_degil", "deger": "Not Defteri"}}
]}
```
