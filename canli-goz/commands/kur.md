---
description: Canlı göz için Python ortamını kurar (ilk kullanımdan önce bir kez)
---

Canlı göz eklentisinin kurulum betiğini çalıştır ve sonucu kullanıcıya bildir:

```
powershell -NoProfile -ExecutionPolicy Bypass -File "${CLAUDE_PLUGIN_ROOT}\scripts\kur.ps1"
```

Kurulum birkaç dakika sürebilir; zaman aşımını 10 dakika yap. Betik 64-bit Python 3.10+ bulamazsa
kullanıcıya verdiği winget komutunu göster; Python'u kullanıcı onay vermeden kurma.
Başarılı olursa kullanıcıya araçların gelmesi için `/reload-plugins` çalıştırmasını ya da Claude Code'u
yeniden başlatmasını söyle.
