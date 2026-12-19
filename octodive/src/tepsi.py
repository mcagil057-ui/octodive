"""Görev çubuğundaki ahtapot simgesi (saatin yanı).

Simgenin köşesindeki nokta durumu gösterir: yok = boşta, yeşil = çalışıyor/dinliyor, turuncu = onay bekliyor.
Menü: durum, Şimdi durdur, köşedeki ahtapotu aç/kapat, ahtapotun köşesi (+ sesli sunucuda: Octodive'ı kapat).

İki simge çıkmasın: sesli sunucu (kalıcı oturum) simgeyi "asıl" olarak açar ve bir Windows mutex'i tutar;
MCP sunucusu bu mutex'i görürse kendi simgesini açmaz.
pystray yoksa sessizce hiçbir şey yapmaz (Octodive yine çalışır).
"""
import ctypes
import os
import threading
import time

from PIL import Image, ImageDraw

import ayar_sayfasi
import ayarlar
import kose as K

SIMGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude-plugin", "icon.png")
NOKTA = {"calisiyor": "#2FBF71", "dinliyor": "#2FBF71", "dusunuyor": "#2FBF71", "konusuyor": "#2FBF71",
         "onay": "#F2A33A"}
YAZI = {"gizli": "boşta", "bosta": "boşta", "calisiyor": "çalışıyor", "onay": "onayını bekliyor",
        "dinliyor": "dinliyor", "dusunuyor": "düşünüyor", "konusuyor": "konuşuyor"}
KOSE_ADI = {"sag-alt": "Sağ alt", "sol-alt": "Sol alt", "sag-ust": "Sağ üst", "sol-ust": "Sol üst"}
MUTEX = "Local\\OctodiveTepsi"

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.CreateMutexW.restype = ctypes.c_void_p
_kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
_kernel32.OpenMutexW.restype = ctypes.c_void_p
_kernel32.OpenMutexW.argtypes = [ctypes.c_uint32, ctypes.c_bool, ctypes.c_wchar_p]
_kernel32.CloseHandle.argtypes = [ctypes.c_void_p]


def asil_tepsi_var():
    h = _kernel32.OpenMutexW(0x00100000, False, MUTEX)  # SYNCHRONIZE
    if h:
        _kernel32.CloseHandle(h)
        return True
    return False


def _simgeler():
    temel = Image.open(SIMGE).convert("RGBA").resize((64, 64), Image.LANCZOS)
    out = {"gizli": temel, "bosta": temel}
    for durum, renk in NOKTA.items():
        im = temel.copy()
        d = ImageDraw.Draw(im)
        d.ellipse([40, 40, 63, 63], fill="#FFFFFF")
        d.ellipse([43, 43, 60, 60], fill=renk)
        out[durum] = im
    return out


class Tepsi:
    def __init__(self, ahtapot: "K.Kose", durdur=None, mesgul=None, cikis=None, asil=False):
        """durdur(): "Şimdi durdur" ne yapsın (varsayılan: bu süreçteki refleksi kes).
        mesgul(): "Şimdi durdur" ne zaman etkin. cikis(): verilirse menüde "Octodive'ı kapat" çıkar.
        asil=True: sesli sunucunun simgesi; MCP sunucuları ikinci simge açmaz."""
        self.ahtapot = ahtapot
        self.durdur = durdur or K.DURDUR.set
        self.mesgul = mesgul or (lambda: ahtapot.durum() not in ("gizli", "bosta"))
        self.cikis = cikis
        self.simge = None
        self.calisiyor = False
        self._mutex = None
        if asil:
            self._mutex = _kernel32.CreateMutexW(None, False, MUTEX)
        elif asil_tepsi_var():
            return
        try:
            import pystray  # noqa: F401
        except Exception:
            return
        threading.Thread(target=self._calis, daemon=True, name="tepsi").start()

    def _gorunen_durum(self):
        a = self.ahtapot
        d = a.durum()
        if a.gizle_zamani and time.time() >= a.gizle_zamani:
            d = a.varsayilan
        if d == "bosta" and K.bos_gecen_sn() > K.uyku_sn():
            return "uyuyor"
        return d

    def _calis(self):
        import pystray
        from pystray import Menu, MenuItem as M
        simgeler = _simgeler()
        a = self.ahtapot
        yazi = dict(YAZI, uyuyor="uyuyor")

        def durum_yazisi(_):
            return f"Octodive: {yazi.get(self._gorunen_durum(), 'boşta')}"

        def durdur(_ikon, _oge):
            self.durdur()

        def ahtapot_degistir(_ikon, _oge):
            a.kapali = not a.kapali

        def kose_ogesi(ad):
            return M(KOSE_ADI[ad], lambda _i, _o: ayarlar.kaydet({"kose": ad}),
                     checked=lambda _o: a.kose_adi == ad, radio=True)

        ogeler = [
            M(durum_yazisi, None, enabled=False),
            Menu.SEPARATOR,
            M("Şimdi durdur", durdur, enabled=lambda _o: self.mesgul()),
            M("Köşedeki ahtapot", ahtapot_degistir, checked=lambda _o: not a.kapali),
            M("Ahtapotun köşesi", Menu(*[kose_ogesi(k) for k in K.KOSELER])),
            M("Ayarlar…", lambda _i, _o: ayar_sayfasi.ac()),
        ]
        if self.cikis:
            ogeler += [Menu.SEPARATOR, M("Octodive'ı kapat", lambda _i, _o: self.cikis())]
        self.simge = pystray.Icon("octodive", simgeler["gizli"], "Octodive: boşta", Menu(*ogeler))

        def izle():
            son = None
            while True:
                d = self._gorunen_durum()
                if d != son and self.simge:
                    self.simge.icon = simgeler.get(d, simgeler["gizli"])
                    self.simge.title = f"Octodive: {yazi.get(d, 'boşta')}"
                    son = d
                time.sleep(0.25)

        threading.Thread(target=izle, daemon=True).start()
        self.calisiyor = True
        self.simge.run()


_tek = None


def tepsi():
    """MCP sunucusunun simgesi (sesli sunucu açıksa açılmaz)."""
    global _tek
    if _tek is None:
        _tek = Tepsi(K.kose())
    return _tek
