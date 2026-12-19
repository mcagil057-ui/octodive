---
description: Octodive ayarları sayfasını açar (ahtapot hep ekranda, uyku süresi, köşe, boyut, konuşma dili, sesli komut/cevap)
---

Octodive'ın ayarlar sayfasını ARKA PLANDA başlat (sayfa 15 dk kullanılmazsa kendiliğinden kapanır):

```
"%LOCALAPPDATA%\octodive\venv\Scripts\python.exe" -u "${CLAUDE_PLUGIN_ROOT}\src\ayar_sayfasi.py"
```

"Octodive ayarları: http://127.0.0.1:..." satırı gelince sayfa varsayılan tarayıcıda açılır; adresi kullanıcıya da ver.
Kullanıcıya kısaca anlat: değişiklikler hemen kaydedilir ve açık Octodive'a bir saniye içinde geçer (boyut hariç:
o yeniden başlatınca). Aynı sayfa görev çubuğundaki ahtapot simgesinin sağ tık menüsünden ("Ayarlar…") de açılır.
Ayarları kullanıcı yerine değiştirme; yalnızca kullanıcı açıkça isterse sayfada ya da
`%LOCALAPPDATA%\octodive\ayarlar.json` dosyasında değiştir.
