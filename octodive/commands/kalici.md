---
description: Hızlı mod ve sesli komut — Claude'u açık tutar (komut başına ~10 sn); Sağ Ctrl'e basılı tutup konuşarak komut verilir
---

Octodive'ın kalıcı oturum sunucusunu ARKA PLANDA başlat (açık kalmalı):

```
"%LOCALAPPDATA%\octodive\venv\Scripts\python.exe" -u "${CLAUDE_PLUGIN_ROOT}\src\kalici.py" baslat
```

"Sesli komut açık" satırı gelene kadar bekle (ilk açılış ~45 sn). 8765 portu doluysa (eski bir kalıcı sunucu
açıksa) kullanıcıya söyle; kapatmadan önce sor ya da `OCTODIVE_PORT` ile başka port kullan.
Sonra kullanıcıya şunu anlat:
- **Sesli komut:** Sağ Ctrl'e basılı tut (bip + yeşil dalgalı ahtapot), konuş, bırak. Konuşma bilgisayarda
  yazıya çevrilir (internet gerekmez), cevap seçili dilde sesle okunur. Ctrl+C gibi kısayollar etkilenmez. Dil ve diğer ayarlar: `/octodive:ayarlar`.
  Sesli komutu kapatmak için `OCTODIVE_SES=0`.
- Komutlar http://127.0.0.1:8765 adresine POST ile gönderilir (gövde = komut metni).
- Komut satırından: `"%LOCALAPPDATA%\octodive\venv\Scripts\python.exe" "${CLAUDE_PLUGIN_ROOT}\src\kalici.py" "Not Defteri'ni aç"`
- Bu oturum ayrı bir Claude oturumudur ve yalnızca octodive araçlarını kullanabilir.
- Kapatmak için arka plan görevini durdurmak yeterli.
