"""Köşedeki ahtapot: Octodive bilgisayarı kullanırken ekranın köşesinde belirir.

- Çerçevesiz, yumuşak kenarlı (katmanlı pencere, piksel başına saydamlık), hafif gölgeli.
- Odak çalmaz (WS_EX_NOACTIVATE), tıklamalar içinden geçer (WS_EX_TRANSPARENT).
- Ekran yakalamaya görünmez (WDA_EXCLUDEFROMCAPTURE): Octodive onu "ekran değişiyor" sanmaz,
  Claude'a giden karelerde de görünmez.
- Gözü imleci izler; imleç yaklaşınca başka köşeye kaçar; iş yaparken biraz büyür.
- Durumlar: "calisiyor", "onay" (başının yanında turuncu "?" balonu), "gizli".
Ortam değişkenleri: OCTODIVE_KOSE = sag-ust (varsayılan)|sol-ust|sag-alt|sol-alt|kapali, OCTODIVE_KOSE_BOY = piksel (110).
"""
import ctypes
import ctypes.wintypes as wt
import math
import os
import random
import threading
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Ayrı DLL nesneleri: argtypes ayarlamak el.py / goz.py'deki windll çağrılarını etkilemesin.
u32 = ctypes.WinDLL("user32", use_last_error=True)
g32 = ctypes.WinDLL("gdi32", use_last_error=True)
H = ctypes.c_void_p
I = ctypes.c_int
U = wt.UINT

u32.CreateWindowExW.restype = H
u32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, I, I, I, I, H, H, H, H]
u32.GetDC.restype = H
u32.GetDC.argtypes = [H]
u32.ShowWindow.argtypes = [H, I]
u32.SetWindowPos.argtypes = [H, H, I, I, I, I, U]
u32.SetWindowDisplayAffinity.argtypes = [H, wt.DWORD]
u32.UpdateLayeredWindow.argtypes = [H, H, ctypes.POINTER(wt.POINT), ctypes.POINTER(wt.SIZE), H,
                                    ctypes.POINTER(wt.POINT), wt.DWORD, ctypes.c_void_p, wt.DWORD]
u32.PeekMessageW.argtypes = [ctypes.POINTER(wt.MSG), H, U, U, U]
u32.TranslateMessage.argtypes = [ctypes.POINTER(wt.MSG)]
u32.DispatchMessageW.argtypes = [ctypes.POINTER(wt.MSG)]
u32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
u32.FindWindowExW.restype = H
u32.FindWindowExW.argtypes = [H, H, wt.LPCWSTR, wt.LPCWSTR]
u32.GetWindowThreadProcessId.argtypes = [H, ctypes.POINTER(wt.DWORD)]
u32.IsWindowVisible.argtypes = [H]
u32.SystemParametersInfoW.argtypes = [U, U, ctypes.c_void_p, U]
g32.CreateCompatibleDC.restype = H
g32.CreateCompatibleDC.argtypes = [H]
g32.CreateDIBSection.restype = H
g32.CreateDIBSection.argtypes = [H, ctypes.c_void_p, U, ctypes.POINTER(ctypes.c_void_p), H, wt.DWORD]
g32.SelectObject.restype = H
g32.SelectObject.argtypes = [H, H]

import ayarlar  # noqa: E402

BOY = ayarlar.al("boy")  # ayarlar sayfasından; değişiklik yeniden başlatınca geçer  # onay beklerken / ilk görünüşte
BUYUK = round(BOY * 1.17)  # iş yaparken biraz büyür
PENCERE = BUYUK + 8
IZ = 48  # pencerenin her yanında hız efekti (çizgiler, gölge izleri) için boş pay
TAM = PENCERE + 2 * IZ
KOSE = "kapali" if os.environ.get("OCTODIVE_KOSE") == "kapali" else ayarlar.al("kose")
KOSELER = ("sag-alt", "sol-alt", "sag-ust", "sol-ust")
KACMA_PAYI = 60  # imleç ahtapota bu kadar piksel yaklaşınca kaçar
R = 256  # çizim çözünürlüğü (son boyun ~2 katı; küçültünce kenarlar yumuşar)
KARE_SAYISI = 60
DONEM = {"calisiyor": 3.2, "onay": 6.0, "dinliyor": 4.5, "dusunuyor": 4.0, "konusuyor": 4.0,
         "bosta": 6.5, "uyuyor": 11.0}  # bacakların bir salınımı (sn)
YESIL = "#2FBF71"


def uyku_sn():
    """Bu kadar süre klavye/fare yoksa ahtapot uyur (ayarlar sayfasından)."""
    return ayarlar.al("uyku_dk") * 60
# Kare aralığı (sn): boştayken ve uykudayken daha seyrek çizilir, işlemciyi yormasın
ARALIK = {"bosta": 0.07, "uyuyor": 0.15}


VERI = os.environ.get("OCTODIVE_VERI") or os.path.join(os.environ.get("LOCALAPPDATA", "."), "octodive")
KOSE_DOSYASI = os.path.join(VERI, "kose_yeri.txt")  # süreçler arası: ahtapot en son hangi köşede


def kose_yaz(ad):
    try:
        os.makedirs(VERI, exist_ok=True)
        with open(KOSE_DOSYASI, "w", encoding="utf-8") as f:
            f.write(ad)
    except Exception:
        pass


def kose_oku():
    try:
        with open(KOSE_DOSYASI, encoding="utf-8") as f:
            ad = f.read().strip()
        return ad if ad in KOSELER else None
    except Exception:
        return None


class _LII(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("dwTime", wt.DWORD)]


def bos_gecen_sn():
    """Kullanıcının son klavye/fare kullanımından beri geçen süre."""
    l = _LII(ctypes.sizeof(_LII), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(l)):
        return 0.0
    return ((ctypes.windll.kernel32.GetTickCount() - l.dwTime) & 0xFFFFFFFF) / 1000.0

# Görev çubuğundaki "Şimdi durdur": refleks bunu görünce işi keser (el.py devralindi()).
DURDUR = threading.Event()

KOL = "#6FB8EA"
GOVDE = "#8CCBF3"
LACI = "#1E3A5F"
TURUNCU = "#F2A33A"
GOZ_MERKEZ = (120, 88)

KOLLAR = [((82, 128), (62, 156), (46, 166), (38, 190)),
          ((102, 138), (98, 166), (86, 180), (88, 206)),
          ((122, 140), (124, 168), (116, 186), (122, 212)),
          ((142, 138), (148, 166), (160, 180), (158, 206))]
IMLEC_KOL = ((160, 128), (180, 148), (196, 148), (202, 130))
IMLEC = [(198, 96), (198, 122), (205, 115), (210, 126), (215, 124), (210, 113), (220, 113)]

S = R / 240.0


def P(x, y):
    return (x * S, y * S)


def _kubik(a, b, c, d, n=40):
    return [((1 - t) ** 3 * a[0] + 3 * (1 - t) ** 2 * t * b[0] + 3 * (1 - t) * t * t * c[0] + t ** 3 * d[0],
             (1 - t) ** 3 * a[1] + 3 * (1 - t) ** 2 * t * b[1] + 3 * (1 - t) * t * t * c[1] + t ** 3 * d[1])
            for t in (i / n for i in range(n + 1))]


def _dondur(noktalar, merkez, derece):
    a = math.radians(derece)
    c, s = math.cos(a), math.sin(a)
    mx, my = merkez
    return [(mx + (x - mx) * c - (y - my) * s, my + (x - mx) * s + (y - my) * c) for x, y in noktalar]


def _tuval():
    img = Image.new("RGBA", (R, R), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def _daire(d, cx, cy, r, renk):
    d.ellipse([*P(cx - r, cy - r), *P(cx + r, cy + r)], fill=renk)


def _damga(d, noktalar, gen, renk):
    r = gen * S / 2
    pts = [P(*q) for q in noktalar]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / (r / 3)))
        for i in range(n + 1):
            x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            d.ellipse([x - r, y - r, x + r, y + r], fill=renk)


def govde_ciz(faz):
    """Gözbebeği olmadan gövde (gözbebeği imlece göre sonradan eklenir) + yumuşak gölge."""
    img, d = _tuval()
    w = 2 * math.pi * faz
    for i, kol in enumerate(KOLLAR):
        _damga(d, _dondur(_kubik(*kol), kol[0], 9 * math.sin(w + i * 1.2)), 13, KOL)
    aci = 4 + 8 * math.sin(w * 2)
    _damga(d, _dondur(_kubik(*IMLEC_KOL), IMLEC_KOL[0], aci), 13, KOL)
    im = _dondur(IMLEC, IMLEC_KOL[0], aci)
    d.polygon([P(*q) for q in im], fill="#FFFFFF")
    _damga(d, im + [im[0]], 2.5, LACI)
    _daire(d, 120, 92, 56, GOVDE)
    d.ellipse([*P(88, 50), *P(116, 66)], fill="#B5DFF8")
    _daire(d, *GOZ_MERKEZ, 25, "#FFFFFF")
    _daire(d, 88, 112, 7, "#F7B6C6")
    _daire(d, 152, 112, 7, "#F7B6C6")
    for t in range(21):  # gülümseme
        u = t / 20
        _daire(d, (1 - u) ** 2 * 111 + 2 * (1 - u) * u * 120 + u * u * 129,
               (1 - u) ** 2 * 118 + 2 * (1 - u) * u * 126 + u * u * 118, 1.5, LACI)
    # gölge: her zeminde seçilsin diye
    ofs = int(3 * S)
    a = img.split()[3].filter(ImageFilter.GaussianBlur(4 * S)).point(lambda v: int(v * 0.30))
    golge = Image.new("RGBA", (R, R), (20, 40, 70, 255))
    golge.putalpha(a)
    taban = Image.new("RGBA", (R, R), (0, 0, 0, 0))
    taban.alpha_composite(golge.crop((0, 0, R, R - ofs)), (0, ofs))
    taban.alpha_composite(img)
    return taban


def gozbebegi_ciz():
    img, d = _tuval()
    _daire(d, *GOZ_MERKEZ, 12, LACI)
    _daire(d, GOZ_MERKEZ[0] + 4, GOZ_MERKEZ[1] - 4, 4, "#FFFFFF")
    return img.crop(img.getbbox())


def kirpik_ciz():
    img, d = _tuval()
    _daire(d, *GOZ_MERKEZ, 26, GOVDE)
    d.arc([*P(101, 76), *P(139, 100)], 20, 160, fill=LACI, width=max(2, int(3.5 * S)))
    return img


def _balon_zemin(renk):
    img, d = _tuval()
    d.polygon([P(186, 54), P(176, 72), P(196, 62)], fill=renk)
    _daire(d, 204, 42, 21, renk)
    return img, d


def balon_ciz():
    """Onay: turuncu "?" balonu."""
    img, d = _balon_zemin(TURUNCU)
    try:
        yazi = ImageFont.truetype("segoeuib.ttf", int(30 * S))
    except Exception:
        yazi = ImageFont.load_default()
    d.text(P(204, 43), "?", fill="#FFFFFF", font=yazi, anchor="mm")
    return img


def dinleme_balonlari(n=8):
    """Dinliyor: yeşil balonda inip kalkan ses dalgası çubukları (n kare)."""
    out = []
    for i in range(n):
        img, d = _balon_zemin(YESIL)
        for j, x in enumerate((194, 204, 214)):
            h = 5 + 8 * abs(math.sin(math.pi * (i / n + j * 0.33)))
            d.rounded_rectangle([*P(x - 2.6, 42 - h), *P(x + 2.6, 42 + h)], radius=2.6 * S, fill="#FFFFFF")
        out.append(img)
    return out


def uyku_balonlari(n=12):
    """Uyurken başın üstünden yükselip kaybolan "z" harfleri (balon yok)."""
    try:
        yazi = [ImageFont.truetype("segoeuib.ttf", int(sz * S)) for sz in (16, 21, 26)]
    except Exception:
        yazi = [ImageFont.load_default()] * 3
    out = []
    for i in range(n):
        img, d = _tuval()
        for j in range(3):
            f = (i / n + j / 3) % 1.0  # 0 → doğar, 1 → kaybolur
            x, y = 168 + 28 * f + 4 * math.sin(f * 6), 70 - 55 * f
            a = int(255 * min(1, f * 4) * (1 - f))
            d.text(P(x, y), "z", fill=(30, 58, 95, a), font=yazi[min(2, int(f * 3))], anchor="mm")
        out.append(img)
    return out


def dusunme_balonlari(n=8):
    """Düşünüyor: mavi balonda sırayla parlayan üç nokta (n kare)."""
    out = []
    for i in range(n):
        img, d = _balon_zemin(KOL)
        for j, x in enumerate((194, 204, 214)):
            parlak = int(i / n * 3) == j
            _daire(d, x, 42, 3.6 if parlak else 2.8, "#FFFFFF" if parlak else "#DCEFFB")
        out.append(img)
    return out


def agiz_ciz(a):
    """Konuşurken açık ağız; a: 0..1 açıklık (gülümsemenin üstüne çizilir)."""
    img, d = _tuval()
    h = 3 + 12 * a
    ust, alt = 118 - h * 0.2, 118 + h * 0.8
    d.ellipse([*P(110, ust), *P(130, alt)], fill=LACI)
    if a > 0.35:  # dil
        d.chord([*P(113, alt - 7 * a), *P(127, alt + 3 * a)], 180, 360, fill="#F7B6C6")
    return img


def baska_ahtapot_gorunur():
    """Başka bir süreçteki köşe ahtapotu (ör. Claude işe başlayınca MCP sunucusununki) görünüyor mu?"""
    ben = os.getpid()
    h = None
    while True:
        h = u32.FindWindowExW(None, h, "Static", "Octodive")
        if not h:
            return False
        pid = wt.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value != ben and u32.IsWindowVisible(h):
            return True


class BF(ctypes.Structure):
    _fields_ = [("op", ctypes.c_ubyte), ("flags", ctypes.c_ubyte), ("alpha", ctypes.c_ubyte), ("fmt", ctypes.c_ubyte)]


class BIH(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                ("biBitCount", wt.WORD), ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD), ("renk", wt.DWORD)]


class Kose:
    def __init__(self):
        self.istenen = "gizli"
        self.gizle_zamani = None
        self.hazir = threading.Event()
        self.hwnd = None
        self.yakalama_disi = False
        self.kapali = KOSE == "kapali"  # görev çubuğundan açılıp kapatılabilir
        self.kose_adi = KOSE if KOSE in KOSELER else "sag-ust"
        self.yeni_kose = None  # menüden istenen köşe
        self.kacis_sayisi = 0
        self.son_hata = None
        self.varsayilan = "gizli"
        self.hep_destekli = False  # True: "hep ekranda" ayarı bu süreçte uygulanır (sesli sunucu)  # iş bitince dönülecek hâl; "bosta" = ahtapot hep ekranda
        self.agiz = None  # (başlangıç zamanı, ses zarfı 0..1 dizisi, adım sn): konuşurken ağız bununla oynar
        self.yol_ver = False  # True: başka süreçte ahtapot görünürken kendini gizle (sesli dinleyici)
        self.kayit = None  # hata ayıklama: liste verilirse her an (t, imleç, konum, köşe) eklenir
        self.gozbebegi = [0.0, 0.0]
        self.boy = BOY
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

    # --- konum yardımcıları (köşe iş parçacığında çağrılır) ---
    @staticmethod
    def _konum(kose_adi=None):
        """Pencerenin sol üst köşesi (çalışma alanı = görev çubuğu hariç)."""
        kose_adi = kose_adi or (KOSE if KOSE in KOSELER else "sag-ust")
        r = wt.RECT()
        u32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0)  # SPI_GETWORKAREA
        bosluk = 10
        x = r.right - PENCERE - bosluk if "sag" in kose_adi else r.left + bosluk
        y = r.bottom - PENCERE - bosluk if "alt" in kose_adi else r.top + bosluk
        return x, y

    @staticmethod
    def _yakin(xy, p):
        x, y = xy
        return (x - KACMA_PAYI <= p.x <= x + PENCERE + KACMA_PAYI and
                y - KACMA_PAYI <= p.y <= y + PENCERE + KACMA_PAYI)

    def _kacis_yeri(self, p):
        """Önce yatay karşı köşe, sonra dikey, sonra çapraz: imleç yakınında olmayan ilki."""
        sag, alt = "sag" in self.kose_adi, "alt" in self.kose_adi
        adaylar = [("sol" if sag else "sag") + "-" + ("alt" if alt else "ust"),
                   ("sag" if sag else "sol") + "-" + ("ust" if alt else "alt"),
                   ("sol" if sag else "sag") + "-" + ("ust" if alt else "alt")]
        for ad in adaylar:
            if not self._yakin(self._konum(ad), p):
                return ad
        return None

    def _yol(self, ad):
        """Yeni köşeye kayan konumlar (~1,5 sn; başta hızlı, sona doğru yavaş)."""
        self.kose_adi = ad
        kose_yaz(ad)
        hx, hy = self._konum(ad)
        sx, sy = self.xy
        n = 38  # 38 adım × 40 ms
        return [(round(sx + (hx - sx) * (1 - (1 - k / n) ** 3)), round(sy + (hy - sy) * (1 - (1 - k / n) ** 3)))
                for k in range(1, n + 1)]

    @staticmethod
    def _hiz_efekti(tuval, ahtapot, ox, oy, s, hiz):
        """Kaçarken: arkada hız çizgileri ve sönen gölge izleri, gidiş yönüne eğilme.
        Etki hızla orantılı: kalkışta en güçlü, varınca kaybolur. Eğilmiş ahtapotu döndürür."""
        vx, vy = hiz
        sp = math.hypot(vx, vy)
        if sp < 2:
            return ahtapot
        f = min(1.0, sp / 25)
        ux, uy = vx / sp, vy / sp
        if abs(ux) > 0.3:  # yatay giderken öne eğil
            ahtapot = ahtapot.rotate(-10 * f * ux, resample=Image.BICUBIC)
        cx, cy = ox + s / 2, oy + s / 2
        katman = Image.new("RGBA", tuval.size, (0, 0, 0, 0))
        dr = ImageDraw.Draw(katman)
        for o, boy in ((-0.24, 0.6), (0.0, 0.95), (0.24, 0.7)):
            px, py = -uy * o * s, ux * o * s
            bas = (cx - ux * s * 0.40 + px, cy - uy * s * 0.40 + py)
            L = IZ * f * boy + s * 0.15
            dr.line([bas, (bas[0] - ux * L, bas[1] - uy * L)], fill=(111, 184, 234, int(200 * f)), width=4)
        tuval.alpha_composite(katman)
        alfa = ahtapot.split()[3]
        for k, a in ((3, 0.10), (2, 0.18), (1, 0.30)):
            iz = ahtapot.copy()
            iz.putalpha(alfa.point(lambda v, a=a: int(v * a * f)))
            uz = IZ * 0.8 * f * k / 3
            tuval.alpha_composite(iz, (max(0, int(ox - ux * uz)), max(0, int(oy - uy * uz))))
        return ahtapot

    # --- köşe iş parçacığı ---
    def _calis(self):
        try:  # bu iş parçacığında fiziksel piksel: imleç ve pencere aynı ölçüde
            u32.SetThreadDpiAwarenessContext.restype = H
            u32.SetThreadDpiAwarenessContext.argtypes = [H]
            u32.SetThreadDpiAwarenessContext(H(-4))
        except Exception:
            pass
        govdeler = [govde_ciz(i / KARE_SAYISI) for i in range(KARE_SAYISI)]
        bebek = gozbebegi_ciz()
        kirpik = kirpik_ciz()
        uyku = uyku_balonlari()
        balon = balon_ciz()
        dinleme = dinleme_balonlari()
        dusunme = dusunme_balonlari()
        agizlar = [None] + [agiz_ciz(k / 5) for k in range(1, 6)]
        yol_kontrol = [0.0, False]

        self.xy = list(self._konum(self.kose_adi))
        stil = 0x20 | 0x08000000 | 0x80 | 0x8  # TRANSPARENT|NOACTIVATE|TOOLWINDOW|TOPMOST
        hwnd = u32.CreateWindowExW(stil, "STATIC", "Octodive", 0x80000000, self.xy[0] - IZ, self.xy[1] - IZ, TAM, TAM,
                                   None, None, None, None)
        self.hwnd = hwnd
        # Sıra önemli: WDA_EXCLUDEFROMCAPTURE, WS_EX_LAYERED eklenmeden ÖNCE verilmeli (sonra hata 8 döner).
        self.yakalama_disi = bool(u32.SetWindowDisplayAffinity(hwnd, 0x11))
        u32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        u32.SetWindowLongPtrW.argtypes = [H, I, ctypes.c_ssize_t]
        u32.SetWindowLongPtrW(hwnd, -20, stil | 0x80000)  # + WS_EX_LAYERED
        ekran = u32.GetDC(None)
        mdc = g32.CreateCompatibleDC(ekran)
        bih = BIH(ctypes.sizeof(BIH) - 4, TAM, -TAM, 1, 32, 0, 0, 0, 0, 0, 0, 0)
        bitler = ctypes.c_void_p()
        bmp = g32.CreateDIBSection(ekran, ctypes.byref(bih), 0, ctypes.byref(bitler), None, 0)
        g32.SelectObject(mdc, bmp)
        karisim = BF(0, 0, 255, 1)  # AC_SRC_OVER, AC_SRC_ALPHA
        self.hazir.set()

        msg = wt.MSG()
        gorunur = False
        faz = 0.0
        kayma = []
        hiz = (0.0, 0.0)
        kirp_zamani = time.time() + 3
        kirp_bitis = 0.0
        son = time.time()
        ist = "gizli"
        ayar_kose = ayarlar.al("kose")
        while True:
            while u32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                u32.TranslateMessage(ctypes.byref(msg))
                u32.DispatchMessageW(ctypes.byref(msg))
            simdi = time.time()
            dt, son = min(0.2, simdi - son), simdi
            try:
                a = ayarlar.hepsi()  # ayarlar sayfasındaki değişiklikler (saniyede bir yoklanır)
                if a["kose"] != ayar_kose:
                    ayar_kose = a["kose"]
                    self.kose_sec(ayar_kose)
                if self.hep_destekli:
                    hedef = "bosta" if a["hep_gorunsun"] else "gizli"
                    if self.varsayilan != hedef:
                        self.varsayilan = hedef
                        if self.istenen in ("gizli", "bosta") and not self.gizle_zamani:
                            self.istenen = hedef
                if self.gizle_zamani and simdi >= self.gizle_zamani:
                    self.istenen, self.gizle_zamani = self.varsayilan, None
                if self.yeni_kose:
                    ad, self.yeni_kose = self.yeni_kose, None
                    if gorunur:
                        kayma = self._yol(ad)
                    else:
                        self.kose_adi, kayma = ad, []
                        kose_yaz(ad)
                        self.xy = list(self._konum(ad))
                ist = "gizli" if self.kapali else self.istenen
                if ist == "bosta" and bos_gecen_sn() > uyku_sn():
                    ist = "uyuyor"
                if self.yol_ver and ist not in ("gizli", "konusuyor"):
                    if simdi - yol_kontrol[0] > 0.3:
                        yol_kontrol[:] = [simdi, baska_ahtapot_gorunur()]
                    if yol_kontrol[1]:
                        ist = "gizli"
                if ist == "gizli":
                    if gorunur:
                        u32.ShowWindow(hwnd, 0)
                        gorunur = False
                        self.boy = BOY
                    time.sleep(0.1)
                    continue
                if not gorunur and not kayma:  # belirirken öbür süreçteki ahtapotun son köşesini kullan
                    ortak = kose_oku()
                    if ortak and ortak != self.kose_adi:
                        self.kose_adi = ortak
                        self.xy = list(self._konum(ortak))

                p = wt.POINT()
                u32.GetCursorPos(ctypes.byref(p))
                if gorunur and not kayma and self._yakin(self.xy, p):
                    yer = self._kacis_yeri(p)
                    if yer:
                        self.kacis_sayisi += 1
                        kayma = self._yol(yer)
                if kayma:
                    eski = self.xy
                    self.xy = list(kayma.pop(0))
                    hiz = (self.xy[0] - eski[0], self.xy[1] - eski[1])
                else:
                    hiz = (hiz[0] * 0.5, hiz[1] * 0.5)
                if self.kayit is not None:
                    self.kayit.append((round(simdi, 2), p.x, p.y, *self.xy, self.kose_adi))

                faz = (faz + dt / DONEM.get(ist, 3.2)) % 1.0
                hedef = BUYUK if ist in ("calisiyor", "dinliyor", "konusuyor") else BOY
                self.boy += (hedef - self.boy) * min(1.0, dt * 6)
                s = int(round(self.boy))
                ax = PENCERE - s if "sag" in self.kose_adi else 0
                ay = PENCERE - s if "alt" in self.kose_adi else 0

                # göz imleci izler (ekrandaki göz merkezinden imlece doğru, en fazla 8 birim)
                ex = self.xy[0] + ax + GOZ_MERKEZ[0] * s / 240
                ey = self.xy[1] + ay + GOZ_MERKEZ[1] * s / 240
                dx, dy = p.x - ex, p.y - ey
                uz = math.hypot(dx, dy) or 1.0
                m = 8 * min(1.0, uz / 150)
                k = min(1.0, dt * 14)
                self.gozbebegi[0] += (dx / uz * m - self.gozbebegi[0]) * k
                self.gozbebegi[1] += (dy / uz * m - self.gozbebegi[1]) * k

                if simdi >= kirp_zamani:
                    kirp_bitis = simdi + 0.14
                    kirp_zamani = simdi + random.uniform(2.5, 6.0)

                img = govdeler[int(faz * KARE_SAYISI) % KARE_SAYISI].copy()
                if ist == "uyuyor":
                    img.alpha_composite(kirpik)
                    img.alpha_composite(uyku[int(simdi * 3) % len(uyku)])
                elif simdi < kirp_bitis:
                    img.alpha_composite(kirpik)
                else:
                    bx = (GOZ_MERKEZ[0] + self.gozbebegi[0] - 12) * S
                    by = (GOZ_MERKEZ[1] + self.gozbebegi[1] - 12) * S
                    img.alpha_composite(bebek, (int(round(bx)), int(round(by))))
                if ist == "onay":
                    img.alpha_composite(balon)
                elif ist == "dinliyor":
                    img.alpha_composite(dinleme[int(simdi * 10) % len(dinleme)])
                elif ist == "dusunuyor":
                    img.alpha_composite(dusunme[int(simdi * 4) % len(dusunme)])
                elif ist == "konusuyor" and self.agiz:
                    t_bas, zarf, adim = self.agiz
                    k = int((simdi - t_bas) / adim)
                    seviye = int(round(float(zarf[k]) * 5)) if 0 <= k < len(zarf) else 0
                    if seviye:
                        img.alpha_composite(agizlar[seviye])
                tuval = Image.new("RGBA", (TAM, TAM), (0, 0, 0, 0))
                ahtapot = img.resize((s, s), Image.LANCZOS)
                ox, oy = IZ + ax, IZ + ay
                ahtapot = self._hiz_efekti(tuval, ahtapot, ox, oy, s, hiz)
                tuval.alpha_composite(ahtapot, (ox, oy))

                a = np.asarray(tuval, dtype=np.uint16)
                alfa = a[..., 3]
                bgra = np.empty((TAM, TAM, 4), np.uint8)
                bgra[..., 0] = a[..., 2] * alfa // 255
                bgra[..., 1] = a[..., 1] * alfa // 255
                bgra[..., 2] = a[..., 0] * alfa // 255
                bgra[..., 3] = alfa
                ctypes.memmove(bitler, bgra.ctypes.data, bgra.nbytes)
                u32.UpdateLayeredWindow(hwnd, ekran, ctypes.byref(wt.POINT(self.xy[0] - IZ, self.xy[1] - IZ)),
                                        ctypes.byref(wt.SIZE(TAM, TAM)), mdc,
                                        ctypes.byref(wt.POINT(0, 0)), 0, ctypes.byref(karisim), 2)
                if not gorunur:
                    u32.SetWindowPos(hwnd, H(-1), 0, 0, 0, 0, 0x1 | 0x2 | 0x10)  # TOPMOST, NOSIZE|NOMOVE|NOACTIVATE
                    u32.ShowWindow(hwnd, 4)  # SW_SHOWNOACTIVATE
                    gorunur = True
            except Exception as e:  # döngü asla ölmesin; hata kaydedilir
                self.son_hata = repr(e)
            aralik = 0.04 if kayma else ARALIK.get(ist, 0.04)
            time.sleep(max(0.0, aralik - (time.time() - simdi)))


_tek = None


def kose():
    """Süreç başına tek köşe penceresi."""
    global _tek
    if _tek is None:
        _tek = Kose()
    return _tek
