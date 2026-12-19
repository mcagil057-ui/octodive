"""Ayarlar sayfası: bilgisayarda çalışan küçük bir yerel web sayfası (yalnızca 127.0.0.1).

Görev çubuğu simgesinin "Ayarlar…" menüsü ac() ile açar. Tek başına da çalışır:
    python ayar_sayfasi.py        (sayfayı açar; 15 dk kullanılmazsa kapanır)
Değişiklikler ayarlar.json'a yazılır; açık Octodive süreçleri bir saniye içinde uygular.
Başka sitelerin bu ayarları değiştirememesi için her kayıt, sayfaya gömülü rastgele bir anahtar ister.
"""
import json
import os
import secrets
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ayarlar  # noqa: E402

SAYFA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ayar_sayfasi.html")
SIMGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude-plugin", "icon.png")
PORT = int(os.environ.get("OCTODIVE_AYAR_PORT", "8766"))
ANAHTAR = secrets.token_urlsafe(24)

_sunucu = None
_kilit = threading.Lock()
son_kullanim = time.time()


def _sesler():
    try:
        import ses
        return ses.sesler()
    except Exception:
        return []


def kisa_ad(ad):
    """'Microsoft Zira Desktop - English (United States)' -> 'Zira'."""
    ad = (ad or "").split(" - ")[0].replace("Microsoft", "").replace("Desktop", "").strip()
    return ad or None


def _veri():
    """Diller: hazır 8 dil + bilgisayarda sesi yüklü (ve Whisper'ın anladığı) diğer diller; her dilin sesleri."""
    sesler = _sesler()
    gruplar = {}
    for s in sesler:
        k = ayarlar.whisper_kodu(s["dil"])
        if k:
            gruplar.setdefault(k, []).append(s)
    kodlar = list(ayarlar.DILLER) + sorted(k for k in gruplar if k not in ayarlar.DILLER)
    secili = ayarlar.al("dil")
    if secili not in kodlar:
        kodlar.append(secili)
    diller = []
    for kod in kodlar:
        uyan = sorted(gruplar.get(kod, []), key=lambda s: s["tur"] != "onecore")
        diller.append({"kod": kod, "ad": ayarlar.dil_bilgisi(kod)["ad"], "hazir": kod in ayarlar.DILLER,
                       "sesler": [{"ad": s["ad"], "kisa": kisa_ad(s["ad"]), "bolge": s["dil"]} for s in uyan]})
    return {"ayarlar": _ayarlar(), "diller": diller}


def _ayarlar():
    """ayarlar.json + açılışta başlama (Başlangıç kısayolu var mı; dosyada tutulmaz)."""
    import baslangic
    a = ayarlar.hepsi()
    a["otomatik_basla"] = baslangic.var_mi()
    return a


class _Isleyici(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _gonder(self, kod, govde, tur="application/json; charset=utf-8"):
        if isinstance(govde, (dict, list)):
            govde = json.dumps(govde, ensure_ascii=False)
        if isinstance(govde, str):
            govde = govde.encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def _yerel_mi(self):
        # DNS yeniden bağlama saldırısına karşı: yalnızca kendi adresimizden gelen istek
        return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

    def do_GET(self):
        global son_kullanim
        son_kullanim = time.time()
        if not self._yerel_mi():
            return self._gonder(403, {"hata": "yasak"})
        if self.path in ("/", "/index.html"):
            with open(SAYFA, encoding="utf-8") as f:
                html = f.read().replace("__ANAHTAR__", ANAHTAR)
            return self._gonder(200, html, "text/html; charset=utf-8")
        if self.path == "/simge.png":
            with open(SIMGE, "rb") as f:
                return self._gonder(200, f.read(), "image/png")
        if self.path == "/veri":
            return self._gonder(200, _veri())
        self._gonder(404, {"hata": "yok"})

    def do_POST(self):
        global son_kullanim
        son_kullanim = time.time()
        if not self._yerel_mi() or self.headers.get("X-Octodive") != ANAHTAR:
            return self._gonder(403, {"hata": "yasak"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            istek = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            return self._gonder(400, {"hata": "bozuk istek"})
        if self.path == "/kaydet":
            if "otomatik_basla" in istek:  # Başlangıç klasörüne kısayol koy / kaldır
                import baslangic
                try:
                    baslangic.ekle() if istek.pop("otomatik_basla") else baslangic.kaldir()
                except Exception as e:
                    return self._gonder(500, {"hata": f"{type(e).__name__}: {e}"})
            if istek:
                ayarlar.kaydet(istek)
            return self._gonder(200, {"ayarlar": _ayarlar()})
        if self.path == "/dene":  # seçili dilin sesiyle örnek cümle
            try:
                import ses
                kod = istek.get("dil") or ayarlar.al("dil")
                s = ses.ses_sec(kod)
                if istek.get("ses"):
                    s = next((x for x in ses.sesler() if x["ad"] == istek["ses"]), s)
                if not s:
                    return self._gonder(200, {"tamam": False, "hata": "ses_yok"})  # sayfa kendi dilinde yazar
                bilgi = ayarlar.dil_bilgisi(kod)
                metin = bilgi["hazir"] if bilgi["kod"] in ayarlar.DILLER else bilgi["ad"]  # listede yoksa dilin kendi adı
                veri = (ses._onecore if s["tur"] == "onecore" else ses._sapi)(metin, s["ad"])
                ses._cal(veri, False)
                return self._gonder(200, {"tamam": True, "ses": kisa_ad(s["ad"])})
            except Exception as e:
                return self._gonder(200, {"tamam": False, "hata": f"{type(e).__name__}: {e}"})
        self._gonder(404, {"hata": "yok"})


def baslat():
    """Sunucuyu (bir kez) başlatır, adresini döndürür."""
    global _sunucu
    with _kilit:
        if _sunucu is None:
            try:
                _sunucu = ThreadingHTTPServer(("127.0.0.1", PORT), _Isleyici)
            except OSError:  # port dolu (başka bir Octodive süreci açmış olabilir): boş port
                _sunucu = ThreadingHTTPServer(("127.0.0.1", 0), _Isleyici)
            _sunucu.daemon_threads = True
            threading.Thread(target=_sunucu.serve_forever, daemon=True, name="ayarlar").start()
        return f"http://127.0.0.1:{_sunucu.server_address[1]}/"


def ac():
    adres = baslat()
    webbrowser.open(adres)
    return adres


if __name__ == "__main__":
    print("Octodive ayarları:", ac(), flush=True)
    while time.time() - son_kullanim < 15 * 60:
        time.sleep(5)
