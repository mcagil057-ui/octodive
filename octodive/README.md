<p align="center">
  <img src="assets/ahtapot.svg" width="180" alt="Octodive maskotu: tek gözlü, kolları dalgalanan, bir koluyla fare imleci tutan açık mavi ahtapot">
</p>

# Octodive — Claude Code eklentisi

Claude'a Windows'ta **iş yaparken ekranı görme** yeteneği verir.

> **Skydive benzeri, Claude için.** Octodive; OpenAI'ın Mac için çıkardığı Skydive'daki "iş yaparken ekranı
> canlı izleme" fikrinin Claude ve Windows için açık kaynak karşılığıdır. *Skydive-style screen-aware computer use
> for Claude, on Windows.* Resmi bir ürün değildir; OpenAI ya da Anthropic ile bir bağı yoktur.

Maskotumuz tek gözlü ahtapot: gözü ekranı izlerken kolları iş yapar. Octodive'ın yaptığı da tam bu.

Claude video okuyamaz; bu yüzden iş ikiye bölünür:
- **Claude (beyin):** işin planını adımlar halinde, her adımda "ekranda ne olmalı" beklentisiyle yazar.
- **Refleks (yerel program):** ekranı saniyede ~10 kare izler, adımları uygular, beklenen olur olmaz
  sonrakine geçer, beklenmedik bir şey olursa durur ve Claude'a iş sırasında çekilen kareleri gönderir.

## Kurulum
```
claude plugin marketplace add mcagil057-ui/octodive
claude plugin install octodive@hemcan
```
Sonra Claude'da bir kez: `/octodive:kur` (Python ortamını `%LOCALAPPDATA%\octodive` içine kurar),
ardından `/reload-plugins`.

Gerekenler: Windows 10/11, 64-bit Python 3.10+, Claude Code. API anahtarı gerekmez.

## Kullanım
- Doğal dille: "Not Defteri'ni aç ve merhaba yaz" — beceri kendiliğinden devreye girer.
- Komutla: `/octodive:goz Hesap Makinesi'nde 125×8 hesapla`
- Hızlı mod: `/octodive:kalici` — Claude'u açık tutar, komut başına ~10 sn.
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
- Octodive bilgisayarını kullanırken ekranın sağ üst köşesinde ahtapot belirir; iş yaparken biraz
  büyür, gözüyle imlecini izler. Onay beklerken başının yanında turuncu "?" balonu çıkar.
  Odak çalmaz, tıklamalar içinden geçer, Claude'a giden karelerde görünmez.
  İmleci ahtapota yaklaştırırsan yolundan çekilip hız izleri bırakarak başka köşeye kaçar.
  Yeri: `OCTODIVE_KOSE` = sag-ust (varsayılan) | sol-ust | sag-alt | sol-alt | kapali.
- Görev çubuğunda (saatin yanında) ahtapot simgesi durur: yeşil nokta = çalışıyor, turuncu = onay
  bekliyor. Sağ tık menüsü: **Şimdi durdur**, köşedeki ahtapotu aç/kapat, ahtapotun köşesi.
- Hızlı mod (`/octodive:kalici`) açıkken ahtapot **hep ekranda** durur: boşta gözüyle imlecini izler,
  ara sıra göz kırpar; 3 dakika klavye/fareye dokunmazsan gözlerini kapatıp uyur ("z" balonları),
  dokununca uyanır. Boştayken kareleri seyrek çizer (işlemci ~%0,5). Görev çubuğu menüsünde
  **Octodive'ı kapat** da vardır.

## Ayarlar sayfası
Görev çubuğundaki ahtapot simgesine sağ tık → **Ayarlar…** (ya da `/octodive:ayarlar`). Bilgisayarda yerel
bir sayfa açılır (yalnızca 127.0.0.1); değişiklikler hemen kaydedilir ve açık Octodive'a bir saniye içinde geçer:
- **Hep ekranda dursun** (aç/kapa), **uyuma süresi**, **köşe**, **boyut** (yeniden başlatınca).
- **Konuşma dili:** Türkçe, English, Deutsch, Français, Español, Italiano, Русский, العربية. Octodive seni o
  dilde dinler ve o dilde cevap verir. Sesli okuma için o dilin Windows sesi yüklü olmalı (sayfa söyler;
  Windows Ayarlar → Zaman ve dil → Konuşma → Ses ekle). Bilgisayarda bu 8 dil dışında bir dilin sesi
  yüklüyse (ör. Japonca, Portekizce) o dil de listeye kendiliğinden eklenir.
- **Ses:** o dil için yüklü Windows seslerinden birini seç (ör. İngilizcede Zira ya da David) ya da
  "Otomatik" bırak. **Dinle** düğmesi seçili sesle örnek okur.
- **Bilgisayar açılınca başlasın:** Windows açılınca sesli hızlı mod pencere açmadan kendiliğinden başlar
  (Başlangıç klasörüne `Octodive` kısayolu konur; Görev Yöneticisi → Başlangıç uygulamaları'ndan da kapatılabilir).
  Açılış günlüğü: `%LOCALAPPDATA%\octodive\baslangic_gunlugu.txt`.
- **Sesli komut** ve **sesli cevap** aç/kapa.
- **Sayfa dili:** sağ üstteki dünya simgesinden sayfanın kendi dili seçilir (8 dil; Arapçada sağdan sola).
  Seçilmezse tarayıcının dili kullanılır.

Ayarlar `%LOCALAPPDATA%\octodive\ayarlar.json` dosyasında durur.
  Windows simgeyi önce "^" okunun altına koyar; görev çubuğuna sürükleyerek sabitleyebilirsin.
- Fareyi oynatırsan ya da Esc'e basarsan her şey durur.
- Geri alınamaz adımlarda (gönder, sil, satın al) ekranda onay penceresi açılır. 60 sn içinde cevap
  gelmezse HAYIR sayılır ve adım yapılmaz (`OCTODIVE_ONAY_SN` ortam değişkeniyle değiştirilebilir).
- Ekran görüntüleri bilgisayardan yalnızca Claude'a araç sonucu olarak gider; saklanmaz.
  Araç günlüğü (`%LOCALAPPDATA%\octodive\arac_gunlugu.jsonl`) yalnızca metin tutar.

## Ölçümler (Opus 5.5, i7-6500U dizüstü)
Not Defteri'ni aç–yaz–kapat: klasik ekran-görüntüsü yöntemiyle 13 tur / 19 sn;
Octodive ile 5 tur / 15,6 sn; kalıcı oturumla 2 tur / 9,1 sn.

## Lisans
[MIT](LICENSE)
