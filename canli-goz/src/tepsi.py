"""Görev çubuğundaki ahtapot simgesi (saatin yanı).

Simgenin köşesindeki nokta durumu gösterir: yok = boşta, yeşil = çalışıyor, turuncu = onay bekliyor.
Menü: durum, Şimdi durdur, köşedeki ahtapotu aç/kapat, ahtapotun köşesi.
pystray yoksa sessizce hiçbir şey yapmaz (canlı göz yine çalışır).
"""
import os
import threading
import time

from PIL import Image, ImageDraw

import kose as K

SIMGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude-plugin", "icon.png")
NOKTA = {"calisiyor": "#2FBF71", "onay": "#F2A33A"}
YAZI = {"gizli": "boşta", "calisiyor": "çalışıyor", "onay": "onayını bekliyor"}
KOSE_ADI = {"sag-alt": "Sağ alt", "sol-alt": "Sol alt", "sag-ust": "Sağ üst", "sol-ust": "Sol üst"}


def _simgeler():
    temel = Image.open(SIMGE).convert("RGBA").resize((64, 64), Image.LANCZOS)
    out = {"gizli": temel}
    for durum, renk in NOKTA.items():
        im = temel.copy()
        d = ImageDraw.Draw(im)
        d.ellipse([40, 40, 63, 63], fill="#FFFFFF")
        d.ellipse([43, 43, 60, 60], fill=renk)
        out[durum] = im
    return out


class Tepsi:
    def __init__(self, ahtapot: "K.Kose"):
        self.ahtapot = ahtapot
        self.simge = None
        self.calisiyor = False
        try:
            import pystray  # noqa: F401
        except Exception:
            return
        threading.Thread(target=self._calis, daemon=True, name="tepsi").start()

    def _calis(self):
        import pystray
        from pystray import Menu, MenuItem as M
        simgeler = _simgeler()
        a = self.ahtapot

        def durum_yazisi(_):
            return f"Canlı göz: {YAZI.get(a.durum() if not a.gizle_zamani else 'gizli', 'boşta')}"

        def durdur(_ikon, _oge):
            K.DURDUR.set()

        def ahtapot_degistir(_ikon, _oge):
            a.kapali = not a.kapali

        def kose_ogesi(ad):
            return M(KOSE_ADI[ad], lambda _i, _o: a.kose_sec(ad), checked=lambda _o: a.kose_adi == ad, radio=True)

        menu = Menu(
            M(durum_yazisi, None, enabled=False),
            Menu.SEPARATOR,
            M("Şimdi durdur", durdur, enabled=lambda _o: a.durum() != "gizli"),
            M("Köşedeki ahtapot", ahtapot_degistir, checked=lambda _o: not a.kapali),
            M("Ahtapotun köşesi", Menu(*[kose_ogesi(k) for k in K.KOSELER])),
        )
        self.simge = pystray.Icon("canli-goz", simgeler["gizli"], "Canlı göz: boşta", menu)

        def izle():
            son = None
            while True:
                d = a.durum()
                if a.gizle_zamani and time.time() >= a.gizle_zamani:
                    d = "gizli"
                if d != son and self.simge:
                    self.simge.icon = simgeler.get(d, simgeler["gizli"])
                    self.simge.title = f"Canlı göz: {YAZI.get(d, 'boşta')}"
                    son = d
                time.sleep(0.25)

        threading.Thread(target=izle, daemon=True).start()
        self.calisiyor = True
        self.simge.run()


_tek = None


def tepsi():
    global _tek
    if _tek is None:
        _tek = Tepsi(K.kose())
    return _tek
