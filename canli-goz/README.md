<p align="center">
  <img src="assets/ahtapot.svg" width="180" alt="Canlı göz maskotu: tek gözlü, kolları dalgalanan, bir koluyla fare imleci tutan açık mavi ahtapot">
</p>

# Canlı göz — Claude Code eklentisi

Claude'a Windows'ta **iş yaparken ekranı görme** yeteneği verir (OpenAI Skydive'a benzer fikir).

Maskotumuz tek gözlü ahtapot: gözü ekranı izlerken kolları iş yapar. Canlı gözün yaptığı da tam bu.

Claude video okuyamaz; bu yüzden iş ikiye bölünür:
- **Claude (beyin):** işin planını adımlar halinde, her adımda "ekranda ne olmalı" beklentisiyle yazar.
- **Refleks (yerel program):** ekranı saniyede ~10 kare izler, adımları uygular, beklenen olur olmaz
  sonrakine geçer, beklenmedik bir şey olursa durur ve Claude'a iş sırasında çekilen kareleri gönderir.

## Kurulum
```
claude plugin marketplace add <bu klasörün üstü: canli-goz-eklenti>
claude plugin install canli-goz@hemcan
```
Sonra Claude'da bir kez: `/canli-goz:kur` (Python ortamını `%LOCALAPPDATA%\canli-goz` içine kurar),
ardından `/reload-plugins`.

Gerekenler: Windows 10/11, 64-bit Python 3.10+, Claude Code. API anahtarı gerekmez.

## Kullanım
- Doğal dille: "Not Defteri'ni aç ve merhaba yaz" — beceri kendiliğinden devreye girer.
- Komutla: `/canli-goz:goz Hesap Makinesi'nde 125×8 hesapla`
- Hızlı mod: `/canli-goz:kalici` — Claude'u açık tutar, komut başına ~10 sn.
- **Sesli komut** (hızlı modla birlikte açılır): **Sağ Ctrl'e basılı tut, konuş, bırak.** Bip sesi ve
  köşedeki ahtapotun yeşil dalga balonu dinlediğini gösterir; "…" balonu düşündüğünü; cevabı
  okurken ahtapotun ağzı sese göre açılıp kapanır. Konuşma
  bilgisayarda Whisper ile yazıya çevrilir (internet ve API anahtarı gerekmez, ~3–4 sn), Claude işi
  yapar, cevabı Windows'un Türkçe sesiyle söyler. Mikrofon yalnızca tuş basılıyken açıktır; Sağ Ctrl
  başka bir tuşla birlikte basılırsa (Ctrl+C gibi) komut sayılmaz.

## Araçlar
| Araç | Ne yapar |
|---|---|
| `yap` | Adımları uygular ve uygularken izler; rapor + iş sırasında çekilen kareler döner |
| `ekran_durumu` | Ön pencere, son olaylar, tıklanabilir öğeler (yazı olarak) |
| `bekle` | Bir şey olana kadar izleyerek bekler (pencere, öğe, yazı, durgunluk) |
| `klip` | Son N saniyenin önemli kareleri ve olayları |
| `bolge` | Bir bölgeyi tam çözünürlükte gösterir ve yazısını okur |

## Güvenlik
- Canlı göz bilgisayarını kullanırken ekranın sağ üst köşesinde ahtapot belirir; iş yaparken biraz
  büyür, gözüyle imlecini izler. Onay beklerken başının yanında turuncu "?" balonu çıkar.
  Odak çalmaz, tıklamalar içinden geçer, Claude'a giden karelerde görünmez.
  İmleci ahtapota yaklaştırırsan yolundan çekilip hız izleri bırakarak başka köşeye kaçar.
  Yeri: `CANLI_GOZ_KOSE` = sag-ust (varsayılan) | sol-ust | sag-alt | sol-alt | kapali.
- Görev çubuğunda (saatin yanında) ahtapot simgesi durur: yeşil nokta = çalışıyor, turuncu = onay
  bekliyor. Sağ tık menüsü: **Şimdi durdur**, köşedeki ahtapotu aç/kapat, ahtapotun köşesi.
  Windows simgeyi önce "^" okunun altına koyar; görev çubuğuna sürükleyerek sabitleyebilirsin.
- Fareyi oynatırsan ya da Esc'e basarsan her şey durur.
- Geri alınamaz adımlarda (gönder, sil, satın al) ekranda onay penceresi açılır. 60 sn içinde cevap
  gelmezse HAYIR sayılır ve adım yapılmaz (`CANLI_GOZ_ONAY_SN` ortam değişkeniyle değiştirilebilir).
- Ekran görüntüleri bilgisayardan yalnızca Claude'a araç sonucu olarak gider; saklanmaz.
  Araç günlüğü (`%LOCALAPPDATA%\canli-goz\arac_gunlugu.jsonl`) yalnızca metin tutar.

## Ölçümler (Opus 5.5, i7-6500U dizüstü)
Not Defteri'ni aç–yaz–kapat: klasik ekran-görüntüsü yöntemiyle 13 tur / 19 sn;
canlı gözle 5 tur / 15,6 sn; kalıcı oturumla 2 tur / 9,1 sn.
