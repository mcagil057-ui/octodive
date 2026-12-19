"""Octodive: ekranı sürekli izler, değişimleri ve olayları kaydeder.

Tüm koordinatlar "görüntü koordinatı"dır: ekran GW (1280) genişliğe
küçültülmüş haldeki piksel. Claude'un gördüğü resimle tıkladığı yer aynı olsun diye.
"""
import ctypes
import ctypes.wintypes as wt
import threading
import time
import collections
import asyncio

import numpy as np
import cv2
import mss

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.windll.user32


def on_pencere():
    h = user32.GetForegroundWindow()
    n = user32.GetWindowTextLengthW(h)
    b = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(h, b, n + 1)
    return h, b.value


def imlec():
    p = wt.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


class Kare:
    __slots__ = ("t", "img", "kutu", "oran", "imlec", "neden")

    def __init__(self, t, img, kutu, oran, imlec, neden):
        self.t, self.img, self.kutu, self.oran, self.imlec, self.neden = t, img, kutu, oran, imlec, neden


class Goz:
    def __init__(self, fps=10, tampon_sn=30, gw=1280):
        self.fps, self.tampon_sn, self.gw = fps, tampon_sn, gw
        self.kareler = collections.deque()      # önemli kareler (Kare)
        self.olaylar = collections.deque()      # (t, tur, metin)
        self.cv = threading.Condition()
        self.son = None                          # (t, kucuk_bgr, ham_bgr, oran, kutu)
        self.son_degisim_t = 0.0
        self.calisiyor = False
        self.olcum = {"kare": 0, "sure_toplam": 0.0}
        with mss.MSS() as s:
            m = s.monitors[1]
        self.mon = dict(m)
        self.olcek = min(1.0, gw / m["width"])
        self.gh = int(round(m["height"] * self.olcek))
        self.gw = int(round(m["width"] * self.olcek))

    # --- koordinat çevirme ---
    def ekrana(self, x, y):
        return int(x / self.olcek + self.mon["left"]), int(y / self.olcek + self.mon["top"])

    def goruntuye(self, sx, sy):
        return int((sx - self.mon["left"]) * self.olcek), int((sy - self.mon["top"]) * self.olcek)

    # --- başlat ---
    def baslat(self):
        if self.calisiyor:
            return
        self.calisiyor = True
        # Başlamadan önceki ekranı bilmiyoruz: durgunluk izleme başladığı andan sayılır
        # (yoksa ilk değişime kadar süre 1970'ten sayılıyordu: "1797687818 sn'dir durgun").
        self.baslama_t = time.time()
        if not self.son_degisim_t:
            self.son_degisim_t = self.baslama_t
        threading.Thread(target=self._dongu, daemon=True, name="goz").start()
        threading.Thread(target=self._odak_dongu, daemon=True, name="odak").start()

    def olay(self, tur, metin, t=None):
        with self.cv:
            self.olaylar.append((t or time.time(), tur, metin))

    def _dongu(self):
        aralik = 1.0 / self.fps
        onceki = None
        anahtar_gri = None
        son_anahtar_t = 0.0
        hareketli = False
        _, son_baslik = on_pencere()
        with mss.MSS() as sct:
            while self.calisiyor:
                t0 = time.time()
                ham = np.asarray(sct.grab(self.mon))[:, :, :3]
                kucuk = cv2.resize(ham, (self.gw, self.gh), interpolation=cv2.INTER_AREA)
                gri = cv2.cvtColor(cv2.resize(kucuk, (self.gw // 4, self.gh // 4), interpolation=cv2.INTER_AREA),
                                   cv2.COLOR_BGR2GRAY)
                oran, kutu = 0.0, None
                if onceki is not None:
                    maske = cv2.absdiff(gri, onceki) > 12
                    oran = float(maske.mean())
                    if oran > 0:
                        ys, xs = np.nonzero(maske)
                        kutu = (int(xs.min()) * 4, int(ys.min()) * 4, int(xs.max()) * 4 + 4, int(ys.max()) * 4 + 4)
                onceki = gri
                im = self.goruntuye(*imlec())

                neden = None
                if anahtar_gri is None:
                    neden = "ilk"
                else:
                    akd = cv2.absdiff(gri, anahtar_gri) > 12
                    anahtar_fark = float(akd.mean())
                    if oran > 0.0005:
                        hareketli = True
                        # Skydive gibi: değişim varken saniyede en fazla ~4 kare
                        if anahtar_fark > 0.015 and t0 - son_anahtar_t > 0.25:
                            neden = "degisim"
                    elif hareketli and t0 - self.son_degisim_t > 0.3:
                        hareketli = False
                        if anahtar_fark > 0.002:
                            neden = "durdu"
                    if neden and kutu is None:
                        ys, xs = np.nonzero(akd)
                        if len(xs):
                            kutu = (int(xs.min()) * 4, int(ys.min()) * 4, int(xs.max()) * 4 + 4, int(ys.max()) * 4 + 4)

                h, baslik = on_pencere()
                with self.cv:
                    if oran > 0.0005:
                        self.son_degisim_t = t0
                    self.son = (t0, kucuk, ham, oran, kutu)
                    if baslik != son_baslik:
                        self.olaylar.append((t0, "pencere", baslik or "(başlıksız)"))
                        son_baslik = baslik
                    if neden:
                        self.kareler.append(Kare(t0, kucuk, kutu, oran, im, neden))
                        anahtar_gri = gri
                        son_anahtar_t = t0
                    sinir = t0 - self.tampon_sn
                    while self.kareler and self.kareler[0].t < sinir and len(self.kareler) > 1:
                        self.kareler.popleft()
                    while self.olaylar and self.olaylar[0][0] < sinir:
                        self.olaylar.popleft()
                    self.cv.notify_all()

                gecen = time.time() - t0
                self.olcum["kare"] += 1
                self.olcum["sure_toplam"] += gecen
                if gecen < aralik:
                    time.sleep(aralik - gecen)

    def _odak_dongu(self):
        import uiautomation as auto
        with auto.UIAutomationInitializerInThread():
            son = None
            while self.calisiyor:
                try:
                    c = auto.GetFocusedControl()
                    o = (c.ControlTypeName, c.Name) if c else None
                except Exception:
                    o = None
                if o and o != son:
                    son = o
                    self.olay("odak", f"{o[0]} '{o[1][:60]}'")
                time.sleep(0.2)

    # --- okuma ---
    def anlik(self):
        with self.cv:
            return self.son

    def klip(self, t0, t1=None, en_fazla=6):
        t1 = t1 or time.time()
        with self.cv:
            ks = [k for k in self.kareler if t0 <= k.t <= t1]
            onceki = [k for k in self.kareler if k.t < t0]
            ol = [o for o in self.olaylar if t0 <= o[0] <= t1]
            son = self.son
        # başlangıç durumunu da göster (önceki son kare), sonu da (anlık kare)
        if onceki:
            ks.insert(0, onceki[-1])
        if son and (not ks or son[0] - ks[-1].t > 0.05):
            ks.append(Kare(son[0], son[1], None, 0, self.goruntuye(*imlec()), "simdi"))
        if len(ks) > en_fazla:
            # baş ve son kalsın, arası eşit aralıklı
            idx = np.linspace(0, len(ks) - 1, en_fazla).round().astype(int)
            ks = [ks[i] for i in sorted(set(idx))]
        return ks, ol

    # --- bekleme ---
    def bekle(self, kosul, sure=5.0, iptal=None, aralik=None):
        """kosul() True olana kadar her yeni karede dener. (ok, gecen_sn) döner."""
        t0 = time.time()
        son_deneme = 0.0
        while True:
            simdi = time.time()
            if aralik is None or simdi - son_deneme >= aralik:
                son_deneme = simdi
                try:
                    tuttu = kosul()
                except Exception:  # pencere kapanırken UIA hata verebilir; bir sonraki karede tekrar dene
                    tuttu = False
                if tuttu:
                    return True, simdi - t0
            if iptal:
                neden = iptal()
                if neden:
                    return neden, simdi - t0
            if simdi - t0 > sure:
                return False, simdi - t0
            with self.cv:
                self.cv.wait(timeout=0.15)

    def sakin_mi(self, ms):
        with self.cv:
            return time.time() - self.son_degisim_t >= ms / 1000.0

    def degisti_mi(self, t):
        with self.cv:
            return self.son_degisim_t > t


# --- OCR (Windows'un kendi motoru, çevrimdışı) ---
_ocr_motor = None


def ocr(bgr):
    """BGR görüntüdeki yazıları okur. [(metin, (x1,y1,x2,y2)), ...] satır listesi döner."""
    global _ocr_motor
    from winsdk.windows.media.ocr import OcrEngine
    from winsdk.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat, BitmapAlphaMode
    from winsdk.windows.storage.streams import DataWriter
    if _ocr_motor is None:
        _ocr_motor = OcrEngine.try_create_from_user_profile_languages()
    h, w = bgr.shape[:2]
    bgra = cv2.cvtColor(bgr, cv2.COLOR_BGR2BGRA)
    dw = DataWriter()
    dw.write_bytes(bgra.tobytes())
    sb = SoftwareBitmap.create_copy_from_buffer(dw.detach_buffer(), BitmapPixelFormat.BGRA8, w, h,
                                                BitmapAlphaMode.PREMULTIPLIED)

    async def _calis():
        return await _ocr_motor.recognize_async(sb)

    sonuc = asyncio.run(_calis())
    satirlar = []
    for ln in sonuc.lines:
        xs, ys = [], []
        for wd in ln.words:
            r = wd.bounding_rect
            xs += [r.x, r.x + r.width]
            ys += [r.y, r.y + r.height]
        satirlar.append((ln.text, (int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))) if xs else None))
    return satirlar


def jpeg_etiketli(kare: Kare, t_ref):
    """Kareye zaman, değişen bölge (kırmızı) ve imleç (sarı) çizer; JPEG bayt döner."""
    img = kare.img.copy()
    if kare.kutu:
        x1, y1, x2, y2 = kare.kutu
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 255), 2)
    if kare.imlec:
        cv2.circle(img, kare.imlec, 9, (0, 220, 255), 2)
    etiket = f"t{kare.t - t_ref:+.2f}s  {kare.neden}"
    cv2.rectangle(img, (0, 0), (len(etiket) * 11 + 12, 26), (0, 0, 0), -1)
    cv2.putText(img, etiket, (6, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    ok, b = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 70])
    return b.tobytes()
