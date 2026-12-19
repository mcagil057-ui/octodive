"""Köşedeki ahtapot: canlı göz fareyi/klavyeyi kullanırken ekranın köşesinde belirir.

- Odak çalmaz (WS_EX_NOACTIVATE) ve tıklamalar içinden geçer (WS_EX_TRANSPARENT).
- Ekran yakalamaya görünmez (WDA_EXCLUDEFROMCAPTURE): canlı göz onu "ekran değişiyor" sanmaz,
  Claude'a giden karelerde de görünmez.
- Durumlar: "calisiyor" (kollar hızlı), "onay" (turuncu çerçeve, yavaş; kullanıcıdan cevap bekliyor), "gizli".
Ortam değişkenleri: CANLI_GOZ_KOSE = sag-alt|sol-alt|sag-ust|sol-ust|kapali, CANLI_GOZ_KOSE_BOY = piksel (110).
"""
import ctypes
import ctypes.wintypes as wt
import math
import os
import threading
import time

from PIL import Image, ImageDraw

user32 = ctypes.windll.user32

BOY = int(os.environ.get("CANLI_GOZ_KOSE_BOY", "110"))
KOSE = os.environ.get("CANLI_GOZ_KOSE", "sag-alt")
KARE_SAYISI = 24
ANAHTAR = (255, 0, 255)  # saydam sayılan renk (pencerenin yuvarlak köşeleri)

ZEMIN = "#EAF5FD"
KOL = "#6FB8EA"
GOVDE = "#8CCBF3"
LACI = "#1E3A5F"
CERCEVE = {"calisiyor": "#6FB8EA", "onay": "#F2A33A"}

KOLLAR = [((82, 128), (62, 156), (46, 166), (38, 190)),
          ((102, 138), (98, 166), (86, 180), (88, 206)),
          ((122, 140), (124, 168), (116, 186), (122, 212)),
          ((142, 138), (148, 166), (160, 180), (158, 206))]
IMLEC_KOL = ((160, 128), (180, 148), (196, 148), (202, 130))
IMLEC = [(198, 96), (198, 122), (205, 115), (210, 126), (215, 124), (210, 113), (220, 113)]


def _kubik(a, b, c, d, n=40):
    out = []
    for i in range(n + 1):
        t = i / n
        out.append(((1 - t) ** 3 * a[0] + 3 * (1 - t) ** 2 * t * b[0] + 3 * (1 - t) * t * t * c[0] + t ** 3 * d[0],
                    (1 - t) ** 3 * a[1] + 3 * (1 - t) ** 2 * t * b[1] + 3 * (1 - t) * t * t * c[1] + t ** 3 * d[1]))
    return out


def _dondur(noktalar, merkez, derece):
    a = math.radians(derece)
    c, s = math.cos(a), math.sin(a)
    mx, my = merkez
    return [(mx + (x - mx) * c - (y - my) * s, my + (x - mx) * s + (y - my) * c) for x, y in noktalar]


def kare_ciz(faz, durum="calisiyor", boy=BOY, os_kat=3):
    """faz: 0..1 arası animasyon anı. RGB görüntü döner (köşeler ANAHTAR renginde)."""
    W = boy * os_kat
    S = W / 240.0
    img = Image.new("RGB", (W, W), ZEMIN)
    d = ImageDraw.Draw(img)

    def P(x, y):
        return (x * S, y * S)

    def damga(noktalar, gen, renk):
        r = gen * S / 2
        pts = [P(*q) for q in noktalar]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / (r / 3)))
            for i in range(n + 1):
                x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
                d.ellipse([x - r, y - r, x + r, y + r], fill=renk)

    def daire(cx, cy, r, renk):
        d.ellipse([*P(cx - r, cy - r), *P(cx + r, cy + r)], fill=renk)

    w = 2 * math.pi * faz
    genlik = 9 if durum == "calisiyor" else 3
    for i, kol in enumerate(KOLLAR):
        aci = genlik * math.sin(w + i * 1.2)
        damga(_dondur(_kubik(*kol), kol[0], aci), 13, KOL)
    aci = 4 + (10 if durum == "calisiyor" else 3) * math.sin(w * 2)
    damga(_dondur(_kubik(*IMLEC_KOL), IMLEC_KOL[0], aci), 13, KOL)
    im = _dondur(IMLEC, IMLEC_KOL[0], aci)
    d.polygon([P(*q) for q in im], fill="#FFFFFF")
    damga(im + [im[0]], 2.5, LACI)

    daire(120, 92, 56, GOVDE)
    d.ellipse([*P(88, 50), *P(116, 66)], fill="#B5DFF8")
    kirpik = durum == "calisiyor" and 0.90 <= faz < 0.96
    if kirpik:
        d.ellipse([*P(95, 85), *P(145, 91)], fill="#FFFFFF")
    else:
        daire(120, 88, 25, "#FFFFFF")
        if durum == "onay":
            gx, gy = 0, 3  # kullanıcıya bakar
        else:
            gx, gy = 6 * math.cos(w), 3 * math.sin(2 * w)
        daire(120 + gx, 88 + gy, 12, LACI)
        daire(124 + gx, 84 + gy, 4, "#FFFFFF")
    daire(88, 112, 7, "#F7B6C6")
    daire(152, 112, 7, "#F7B6C6")
    for t in range(21):  # gülümseme
        u = t / 20
        x = (1 - u) ** 2 * 111 + 2 * (1 - u) * u * 120 + u * u * 129
        y = (1 - u) ** 2 * 118 + 2 * (1 - u) * u * 126 + u * u * 118
        daire(x, y, 1.5, LACI)

    img = img.resize((boy, boy), Image.LANCZOS)
    # yuvarlak köşeli kart + durum çerçevesi; dış kenar sert (saydam anahtar renginde saçak kalmasın)
    son = Image.new("RGB", (boy, boy), ANAHTAR)
    maske = Image.new("L", (boy, boy), 0)
    yr = int(boy * 52 / 240)
    ImageDraw.Draw(maske).rounded_rectangle([0, 0, boy - 1, boy - 1], radius=yr, fill=255)
    son.paste(img, (0, 0), maske)
    ImageDraw.Draw(son).rounded_rectangle([1, 1, boy - 2, boy - 2], radius=yr, outline=CERCEVE[durum], width=3)
    return son


KOSELER = ("sag-alt", "sol-alt", "sag-ust", "sol-ust")
KACMA_PAYI = 60  # imleç ahtapota bu kadar piksel yaklaşınca kaçar

# Görev çubuğundaki "Şimdi durdur": refleks bunu görünce işi keser (el.py devralindi()).
DURDUR = threading.Event()


class Kose:
    def __init__(self):
        self.istenen = "gizli"
        self.gizle_zamani = None
        self.hazir = threading.Event()
        self.hwnd = None
        self.kapali = KOSE == "kapali"  # görev çubuğundan açılıp kapatılabilir
        self.kose_adi = KOSE if KOSE in KOSELER else "sag-alt"
        self.yeni_kose = None  # menüden istenen köşe
        self.kacis_sayisi = 0
        threading.Thread(target=self._calis, daemon=True, name="kose").start()

    # --- dışarıdan çağrılanlar (her iş parçacığından güvenli) ---
    def goster(self, durum="calisiyor"):
        self.istenen = durum
        self.gizle_zamani = None

    def gizle(self, gecikme=1.0):
        self.gizle_zamani = time.time() + gecikme

    def durum(self):
        return self.istenen

    def kose_sec(self, ad):
        if ad in KOSELER:
            self.yeni_kose = ad

    # --- tk iş parçacığı ---
    def _calis(self):
        import tkinter as tk
        from PIL import ImageTk
        kok = tk.Tk()
        kok.title("Canlı göz")
        kok.overrideredirect(True)
        kok.attributes("-topmost", True)
        kok.configure(bg="#FF00FF")
        kok.attributes("-transparentcolor", "#FF00FF")
        x, y = self._konum(self.kose_adi)
        self.xy = [x, y]
        kok.geometry(f"{BOY}x{BOY}+{x}+{y}")
        etiket = tk.Label(kok, bd=0, bg="#FF00FF")
        etiket.pack()
        kok.update_idletasks()
        self.hwnd = user32.GetParent(kok.winfo_id()) or kok.winfo_id()
        GWL_EXSTYLE = -20
        stil = user32.GetWindowLongW(self.hwnd, GWL_EXSTYLE)
        stil |= 0x80000 | 0x20 | 0x08000000 | 0x80  # LAYERED | TRANSPARENT | NOACTIVATE | TOOLWINDOW
        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, stil)
        self.yakalama_disi = bool(user32.SetWindowDisplayAffinity(self.hwnd, 0x11))  # WDA_EXCLUDEFROMCAPTURE
        user32.ShowWindow(self.hwnd, 0)

        kareler = {dr: [ImageTk.PhotoImage(kare_ciz(i / KARE_SAYISI, dr)) for i in range(KARE_SAYISI)]
                   for dr in ("calisiyor", "onay")}
        durum = {"gorunur": False, "i": 0, "kayma": []}
        self.hazir.set()

        def tasi(x, y):
            self.xy = [int(x), int(y)]
            user32.SetWindowPos(self.hwnd, -1, int(x), int(y), 0, 0, 0x1 | 0x10)  # NOSIZE | NOACTIVATE

        def kay(hedef_kose):
            """Yeni köşeye yumuşakça kay (yavaşlayarak), ~0,3 sn."""
            self.kose_adi = hedef_kose
            hx, hy = self._konum(hedef_kose)
            sx, sy = self.xy
            n = 12
            durum["kayma"] = [(sx + (hx - sx) * (1 - (1 - k / n) ** 3), sy + (hy - sy) * (1 - (1 - k / n) ** 3))
                              for k in range(1, n + 1)]

            def adim_kay():
                if durum["kayma"]:
                    tasi(*durum["kayma"].pop(0))
                    kok.after(25, adim_kay)
            adim_kay()

        def imlec_yakin(x, y):
            p = wt.POINT()
            user32.GetCursorPos(ctypes.byref(p))
            return (x - KACMA_PAYI <= p.x <= x + BOY + KACMA_PAYI and
                    y - KACMA_PAYI <= p.y <= y + BOY + KACMA_PAYI), (p.x, p.y)

        def kacis_yeri():
            """Önce yatay karşı köşe, olmazsa dikey, olmazsa çapraz: imleç yakınında olmayan ilki."""
            sag, alt = "sag" in self.kose_adi, "alt" in self.kose_adi
            adaylar = [("sol" if sag else "sag") + "-" + ("alt" if alt else "ust"),
                       ("sag" if sag else "sol") + "-" + ("ust" if alt else "alt"),
                       ("sol" if sag else "sag") + "-" + ("ust" if alt else "alt")]
            for ad in adaylar:
                if not imlec_yakin(*self._konum(ad))[0]:
                    return ad
            return None

        def adim():
            if self.gizle_zamani and time.time() >= self.gizle_zamani:
                self.istenen, self.gizle_zamani = "gizli", None
            if self.yeni_kose:
                ad, self.yeni_kose = self.yeni_kose, None
                if durum["gorunur"]:
                    kay(ad)
                else:
                    self.kose_adi = ad
                    tasi(*self._konum(ad))
            ist = "gizli" if self.kapali else self.istenen
            if ist != "gizli" and durum["gorunur"] and not durum["kayma"] and imlec_yakin(*self.xy)[0]:
                yer = kacis_yeri()
                if yer:
                    self.kacis_sayisi += 1
                    kay(yer)
            if ist == "gizli":
                if durum["gorunur"]:
                    user32.ShowWindow(self.hwnd, 0)
                    durum["gorunur"] = False
                kok.after(100, adim)
                return
            durum["i"] = (durum["i"] + 1) % KARE_SAYISI
            etiket.configure(image=kareler[ist][durum["i"]])
            if not durum["gorunur"]:
                user32.SetWindowPos(self.hwnd, -1, 0, 0, 0, 0, 0x1 | 0x2 | 0x10)  # TOPMOST, NOSIZE|NOMOVE|NOACTIVATE
                user32.ShowWindow(self.hwnd, 4)  # SW_SHOWNOACTIVATE
                durum["gorunur"] = True
            kok.after(70 if ist == "calisiyor" else 140, adim)

        adim()
        kok.mainloop()

    @staticmethod
    def _konum(kose_adi=None):
        kose_adi = kose_adi or (KOSE if KOSE in KOSELER else "sag-alt")
        r = wt.RECT()
        user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)  # SPI_GETWORKAREA (görev çubuğu hariç)
        bosluk = 16
        sag = "sag" in kose_adi
        alt = "alt" in kose_adi
        x = r.right - BOY - bosluk if sag else r.left + bosluk
        y = r.bottom - BOY - bosluk if alt else r.top + bosluk
        return x, y


_tek = None


def kose():
    """Süreç başına tek köşe penceresi."""
    global _tek
    if _tek is None:
        _tek = Kose()
    return _tek
