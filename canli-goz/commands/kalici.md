---
description: Hızlı mod — Claude'u açık tutan kalıcı oturum sunucusunu başlatır (komut başına ~10 sn)
---

Canlı gözün kalıcı oturum sunucusunu ARKA PLANDA başlat (açık kalmalı):

```
"%LOCALAPPDATA%\canli-goz\venv\Scripts\python.exe" -u "${CLAUDE_PLUGIN_ROOT}\src\kalici.py" baslat
```

"Hazır" satırı gelene kadar bekle (ilk açılış ~45 sn). Sonra kullanıcıya şunu anlat:
- Komutlar http://127.0.0.1:8765 adresine POST ile gönderilir (gövde = komut metni).
- Komut satırından: `"%LOCALAPPDATA%\canli-goz\venv\Scripts\python.exe" "${CLAUDE_PLUGIN_ROOT}\src\kalici.py" "Not Defteri'ni aç"`
- Bu oturum ayrı bir Claude oturumudur ve yalnızca canli-goz araçlarını kullanabilir.
- Kapatmak için arka plan görevini durdurmak yeterli.
