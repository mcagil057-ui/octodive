"""Kalıcı Claude oturumu: açılış süresini (~22-30 sn) komutların dışına taşır.

- Claude bir kez açılır ve "ısınma" mesajıyla hazırlanır (MCP bağlanır, araçlar yüklenir).
- Komutlar bu açık oturuma gider. Bağlam şişmesin diye her N komutta bir, arka planda önceden
  ısıtılmış YEDEK oturuma geçilir; kullanıcı bu geçişi beklemez.
- Yerel adres: http://127.0.0.1:8765  (POST /komut gövde = komut metni; GET /durum)
  Ses, Telegram ya da kısayol aynı adrese komut gönderebilir.

Sesli komut (varsayılan açık; OCTODIVE_SES=0 kapatır): Sağ Ctrl'e basılı tutup konuş, bırakınca
komut bu oturuma gider, cevap Türkçe sesle okunur (dinle.py).

Kullanım:
  python kalici.py baslat              sunucuyu başlat (açık kalır)
  python kalici.py "Not Defteri'ni aç" komut gönder (sunucu açıkken)
"""
import ctypes
import json
import shutil
import os
import queue
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KOK = os.path.dirname(os.path.abspath(__file__))
VERI = os.environ.get("OCTODIVE_VERI") or os.path.join(os.environ["LOCALAPPDATA"], "octodive")
os.makedirs(VERI, exist_ok=True)
PY = os.path.join(VERI, "venv", "Scripts", "python.exe")
CLAUDE = shutil.which("claude") or "claude"
ADRES = ("127.0.0.1", int(os.environ.get("OCTODIVE_PORT", "8765")))
MODEL = os.environ.get("MODEL", "claude-opus-5-5")
DEGISIM_HER = 6  # bu kadar komuttan sonra taze oturuma geç

EK_TALIMAT = """Sen kullanıcının Windows bilgisayarını octodive araçlarıyla kullanan bir asistansın.
Hızlı ol: işin tamamını mümkünse TEK `yap` çağrısında, her adıma uygun 'bekle' koyarak gönder.
Ekranı bilmiyorsan önce bir kez ekran_durumu çağır. Gereksiz doğrulama turu yapma.
Cevabı kısa ver: ne yaptığını tek cümleyle söyle; bir şey okuman istendiyse sonucu yaz.
Komutlar sesle verilmiş olabilir: yazıya çevirmede küçük hatalar olabilir, anlamı çıkar.
Cevabın sesli okunur: Markdown, liste, kod kullanma; düz ve kısa cümle yaz.
Aksi söylenmedikçe Türkçe cevap ver; komutun başında köşeli parantezle dil belirtilmişse o dilde cevap ver."""

ISINMA = "Hazırlık: ToolSearch ile octodive araçlarını (yap, ekran_durumu, bolge, bekle, klip) yükle. " \
         "Başka hiçbir şey yapma; yalnızca HAZIR yaz."


class Oturum:
    def __init__(self, ad):
        self.ad = ad
        cfg = os.path.join(VERI, "_mcp_kalici.json")
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump({"mcpServers": {"octodive": {"command": PY, "args": [os.path.join(KOK, "sunucu.py")]}}}, f)
        self.p = subprocess.Popen(
            [CLAUDE, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
             "--model", MODEL, "--mcp-config", cfg, "--strict-mcp-config",
             "--allowedTools", "mcp__octodive", "--tools", "ToolSearch", "--permission-mode", "default",
             "--append-system-prompt", EK_TALIMAT, "--no-session-persistence"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="utf-8", cwd=os.environ.get("TEMP"),
            creationflags=0x08000000,  # CREATE_NO_WINDOW: pencere açmadan başlarken konsol belirmesin
            # Bilgisayar meşgulken (ör. açılışta) octodive sunucusu 30 sn'de açılamayabiliyor: 2 dk bekle
            env=dict(os.environ, MCP_TIMEOUT=os.environ.get("MCP_TIMEOUT", "120000")))
        self.q = queue.Queue()
        threading.Thread(target=self._oku, daemon=True).start()
        self.komut_sayisi = 0
        self.hazir = False

    def _oku(self):
        for satir in self.p.stdout:
            try:
                self.q.put((time.time(), json.loads(satir)))
            except Exception:
                pass
        self.q.put((time.time(), {"type": "kapandi"}))

    def gonder(self, metin, zaman_asimi=300):
        t0 = time.time()
        self.p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": metin}}) + "\n")
        self.p.stdin.flush()
        ilk_arac = None
        araclar = []
        while True:
            t, d = self.q.get(timeout=zaman_asimi)
            if d.get("type") == "assistant":
                for c in d.get("message", {}).get("content", []):
                    if c.get("type") == "tool_use":
                        araclar.append(c.get("name", "").replace("mcp__octodive__", ""))
                        ilk_arac = ilk_arac or round(t - t0, 2)
            elif d.get("type") == "result":
                return {"sonuc": d.get("result"), "sure_sn": round(t - t0, 2), "ilk_eylem_sn": ilk_arac,
                        "araclar": araclar, "tur": d.get("num_turns"), "hata": d.get("is_error", False),
                        "oturum": self.ad}
            elif d.get("type") == "kapandi":
                raise RuntimeError("Claude oturumu kapandı")

    def isit(self):
        r = self.gonder(ISINMA)
        self.hazir = True
        return r

    def kapat(self):
        try:
            self.p.stdin.close()
            self.p.wait(timeout=20)
        except Exception:
            self.p.kill()


class Yonetici:
    def __init__(self):
        self.kilit = threading.Lock()
        self.sayac = 0
        self.etkin = self._yeni()
        self.etkin_isinma = self.etkin.isit()
        self.yedek = None
        self._yedek_hazirla()

    def _yeni(self):
        self.sayac += 1
        return Oturum(f"oturum-{self.sayac}")

    def _yedek_hazirla(self):
        def _is():
            o = self._yeni()
            o.isit()
            self.yedek = o
        self.yedek = None
        threading.Thread(target=_is, daemon=True).start()

    def komut(self, metin):
        with self.kilit:
            if self.etkin.komut_sayisi >= DEGISIM_HER and self.yedek and self.yedek.hazir:
                eski, self.etkin = self.etkin, self.yedek
                threading.Thread(target=eski.kapat, daemon=True).start()
                self._yedek_hazirla()
            r = self.etkin.gonder(metin)
            self.etkin.komut_sayisi += 1
            return r

    def durum(self):
        return {"etkin": self.etkin.ad, "komut": self.etkin.komut_sayisi,
                "yedek": (self.yedek.ad if self.yedek and self.yedek.hazir else "hazırlanıyor"),
                "isinma_sn": self.etkin_isinma["sure_sn"]}


def sunucu_baslat():
    t0 = time.time()
    sesli = os.environ.get("OCTODIVE_SES", "1") != "0"
    if sesli:  # konuşma modeli Claude ısınırken yüklensin
        import ses
        threading.Thread(target=ses.model, daemon=True).start()
    print("Claude açılıyor ve ısınıyor...", flush=True)
    y = Yonetici()
    print(f"Hazır ({time.time() - t0:.1f} sn). http://{ADRES[0]}:{ADRES[1]}", flush=True)
    # Köşedeki ahtapot bu süreçte hep ekranda durur (OCTODIVE_HEP_GORUNSUN=0: yalnızca iş sırasında).
    # Claude çalışırken MCP sunucusunun ahtapotu görünür; bu süreçteki ona yol verir.
    aht = None
    try:
        import kose
        aht = kose.kose()
        aht.yol_ver = True
        aht.hep_destekli = True  # "hep ekranda" ayarı (ayarlar sayfası) bu süreçte canlı uygulanır
        import ayarlar
        if ayarlar.al("hep_gorunsun"):
            aht.varsayilan = "bosta"
            aht.goster("bosta")
    except Exception as ex:
        print(f"Köşe ahtapotu açılamadı: {type(ex).__name__}: {ex}", flush=True)
    dinleyici = None
    if sesli:
        try:
            import dinle
            dinleyici = dinle.Dinleyici(y.komut, ahtapot=aht)
            print("Sesli komut açık: Sağ Ctrl'e basılı tutup konuş, bırakınca gider.", flush=True)
            import ayarlar
            ses.konus(ayarlar.dil()["hazir"])
        except Exception as ex:
            print(f"Sesli komut açılamadı: {type(ex).__name__}: {ex}", flush=True)
    if aht:
        try:
            import tepsi

            def durdur():  # refleks Esc'i görünce durur (başka süreçte çalışıyor olsa da)
                ctypes.windll.user32.keybd_event(0x1B, 0, 0, 0)
                time.sleep(0.2)  # refleks tuşu yoklayarak görür: anlık basış kaçabilir
                ctypes.windll.user32.keybd_event(0x1B, 0, 2, 0)

            def cikis():
                print("Octodive kapatılıyor (görev çubuğundan).", flush=True)
                for o in (y.etkin, y.yedek):
                    if o:
                        threading.Thread(target=o.kapat, daemon=True).start()
                time.sleep(1.5)
                os._exit(0)

            tepsi.Tepsi(aht, durdur=durdur, mesgul=lambda: bool(dinleyici and dinleyici.mesgul),
                        cikis=cikis, asil=True)
        except Exception as ex:
            print(f"Görev çubuğu simgesi açılamadı: {type(ex).__name__}: {ex}", flush=True)

    class H(BaseHTTPRequestHandler):
        def _yanit(self, kod, veri):
            b = json.dumps(veri, ensure_ascii=False).encode("utf-8")
            self.send_response(kod)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            self._yanit(200, y.durum())

        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            metin = self.rfile.read(n).decode("utf-8").strip()
            if not metin:
                return self._yanit(400, {"hata": "boş komut"})
            try:
                r = y.komut(metin)
                print(json.dumps(r, ensure_ascii=False), flush=True)
                self._yanit(200, r)
            except Exception as ex:
                self._yanit(500, {"hata": f"{type(ex).__name__}: {ex}"})

        def log_message(self, *a):
            pass

    ThreadingHTTPServer(ADRES, H).serve_forever()


def komut_gonder(metin):
    istek = urllib.request.Request(f"http://{ADRES[0]}:{ADRES[1]}/komut", data=metin.encode("utf-8"), method="POST")
    with urllib.request.urlopen(istek, timeout=600) as r:
        return json.loads(r.read().decode("utf-8"))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "baslat":
        sunucu_baslat()
    elif len(sys.argv) > 1:
        print(json.dumps(komut_gonder(" ".join(sys.argv[1:])), ensure_ascii=False, indent=1))
    else:
        print(__doc__)
