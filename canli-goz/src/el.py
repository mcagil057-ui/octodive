"""El ve refleks: adımları uygular, uygularken ekranı izler.

Her adım: {"eylem": ..., ...parametreler, "bekle": {...}, "onay": "soru metni"}
Eylemler:
  tikla      x, y (görüntü koordinatı)  [cift: true] [sag: true]
  oge_tikla  ad (öğenin adı; tam ya da içinde geçen)  [tur: Button/Edit/...]
  yaz        metin
  tus        kombinasyon ("ctrl+s", "enter", "win+r", "alt+f4")
  kaydir     x, y, miktar (+ aşağı, - yukarı)
  ac         hedef (program, dosya ya da web adresi)
  bekle_sn   sn (düz bekleme; mümkünse kullanma)
Beklentiler ("bekle"):
  {"tur": "pencere", "deger": "Not Defteri"}       ön pencere başlığında geçsin
  {"tur": "pencere_degil", "deger": "Farklı Kaydet"} başlıktan çıksın
  {"tur": "oge", "deger": "Kaydet"}                 ön pencerede bu adlı öğe olsun
  {"tur": "oge_yok", "deger": "Yükleniyor"}         öğe kaybolsun
  {"tur": "yazi", "deger": "Gönderildi"}            ekranda bu yazı görünsün (OCR)
  {"tur": "degisim"}                                ekranda herhangi bir şey değişsin
  {"tur": "sakin", "ms": 400}                        ekran bu kadar süre durgun kalsın
  hepsinde isteğe bağlı "sure" (sn, varsayılan 6)
"""
import ctypes
import ctypes.wintypes as wt
import os
import time

import uiautomation as auto

import goz as G

user32 = ctypes.windll.user32

TUSLAR = {
    "ctrl": auto.Keys.VK_CONTROL, "control": auto.Keys.VK_CONTROL, "shift": auto.Keys.VK_SHIFT,
    "alt": auto.Keys.VK_MENU, "win": auto.Keys.VK_LWIN, "enter": auto.Keys.VK_RETURN,
    "esc": auto.Keys.VK_ESCAPE, "escape": auto.Keys.VK_ESCAPE, "tab": auto.Keys.VK_TAB,
    "backspace": auto.Keys.VK_BACK, "delete": auto.Keys.VK_DELETE, "del": auto.Keys.VK_DELETE,
    "space": auto.Keys.VK_SPACE, "up": auto.Keys.VK_UP, "down": auto.Keys.VK_DOWN,
    "left": auto.Keys.VK_LEFT, "right": auto.Keys.VK_RIGHT, "home": auto.Keys.VK_HOME,
    "end": auto.Keys.VK_END, "pageup": auto.Keys.VK_PRIOR, "pagedown": auto.Keys.VK_NEXT,
}
for _i in range(1, 13):
    TUSLAR[f"f{_i}"] = getattr(auto.Keys, f"VK_F{_i}")

# pywinauto send_keys adları
PW_TUS = {
    "ctrl": "VK_CONTROL", "control": "VK_CONTROL", "shift": "VK_SHIFT", "alt": "VK_MENU", "win": "VK_LWIN",
    "enter": "ENTER", "esc": "ESC", "escape": "ESC", "tab": "TAB", "backspace": "BACKSPACE",
    "delete": "DELETE", "del": "DELETE", "space": "SPACE", "up": "UP", "down": "DOWN", "left": "LEFT",
    "right": "RIGHT", "home": "HOME", "end": "END", "pageup": "PGUP", "pagedown": "PGDN",
}
for _i in range(1, 13):
    PW_TUS[f"f{_i}"] = f"F{_i}"

ETKILESIMLI = {"ButtonControl", "EditControl", "MenuItemControl", "HyperlinkControl", "CheckBoxControl",
               "ComboBoxControl", "ListItemControl", "TabItemControl", "TreeItemControl", "RadioButtonControl",
               "SplitButtonControl", "DocumentControl", "MenuBarControl"}


class Durdu(Exception):
    pass


_ENUM = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def ust_pencereler():
    """Görünür, başlıklı üst düzey pencereler: [(handle, başlık)]. Kendi süreçimizin pencereleri
    (köşedeki ahtapot, onay kutusu) hariç: yoksa 'ac' yeni pencere diye onları öne getirebiliyor."""
    liste = []
    ben = os.getpid()

    def _cb(h, _):
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value == ben:
            return True
        if user32.IsWindowVisible(h):
            n = user32.GetWindowTextLengthW(h)
            if n:
                b = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(h, b, n + 1)
                liste.append((h, b.value))
        return True

    user32.EnumWindows(_ENUM(_cb), 0)
    return liste


def one_getir(h):
    """Pencereyi öne getirir (Windows'un ön plan kilidini AttachThreadInput ile aşar)."""
    kernel32 = ctypes.windll.kernel32
    on = user32.GetForegroundWindow()
    on_is = user32.GetWindowThreadProcessId(on, None)
    ben = kernel32.GetCurrentThreadId()
    if user32.IsIconic(h):
        user32.ShowWindow(h, 9)  # SW_RESTORE
    user32.AttachThreadInput(ben, on_is, True)
    try:
        user32.BringWindowToTop(h)
        user32.SetForegroundWindow(h)
    finally:
        user32.AttachThreadInput(ben, on_is, False)


class El:
    def __init__(self, goz: "G.Goz"):
        self.g = goz
        self.beklenen_imlec = None
        self.kendi_tusum = False
        self.ahtapot = lambda: None  # sunucu köşedeki ahtapotu buraya bağlar

    # --- kullanıcı devraldı mı? ---
    def devralindi(self):
        try:
            import kose
            if kose.DURDUR.is_set():
                return "kullanıcı görev çubuğundaki ahtapottan durdurdu"
        except Exception:
            pass
        if user32.GetAsyncKeyState(0x1B) & 0x8000 and not self.kendi_tusum:
            return "kullanıcı Esc'e bastı"
        if self.beklenen_imlec:
            x, y = G.imlec()
            bx, by = self.beklenen_imlec
            if abs(x - bx) + abs(y - by) > 40:
                return "kullanıcı fareyi aldı"
        return None

    # --- temel eylemler ---
    def _git(self, x, y):
        sx, sy = self.g.ekrana(x, y)
        auto.SetCursorPos(sx, sy)
        self.beklenen_imlec = (sx, sy)
        return sx, sy

    def tikla(self, x, y, cift=False, sag=False):
        sx, sy = self._git(x, y)
        if sag:
            auto.RightClick(sx, sy, waitTime=0)
        elif cift:
            auto.Click(sx, sy, waitTime=0)
            time.sleep(0.05)
            auto.Click(sx, sy, waitTime=0)
        else:
            auto.Click(sx, sy, waitTime=0)
        return f"tıklandı ({x},{y})"

    def _oge_bul(self, ad, tur=None, zaman=0.0):
        kok = auto.ControlFromHandle(user32.GetForegroundWindow())
        if not kok:
            return None
        arg = {"searchDepth": 14}
        if tur:
            ad_tur = tur if tur.endswith("Control") else tur + "Control"
            arg["ControlType"] = getattr(auto.ControlType, ad_tur)
        c = kok.Control(Name=ad, **arg)
        if c.Exists(zaman, 0.1):
            return c
        c = kok.Control(SubName=ad, **arg)
        if c.Exists(0, 0):
            return c
        return None

    def oge_tikla(self, ad, tur=None, cift=False, sag=False):
        c = self._oge_bul(ad, tur, zaman=1.0)
        if not c:
            raise Durdu(f"'{ad}' adlı öğe bulunamadı")
        r = c.BoundingRectangle
        bulunan, tur_adi = c.Name, c.ControlTypeName  # tıklamadan önce oku: tıklayınca öğe kaybolabilir
        x, y = self.g.goruntuye((r.left + r.right) // 2, (r.top + r.bottom) // 2)
        self.tikla(x, y, cift=cift, sag=sag)
        return f"'{bulunan}' ({tur_adi}) tıklandı ({x},{y})"

    def yaz(self, metin):
        self.kendi_tusum = True
        try:
            guvenli = metin.replace("{", "{{").replace("}", "}}")
            auto.SendKeys(guvenli, interval=0.005, waitTime=0, charMode=True)
        finally:
            self.kendi_tusum = False
        return f"yazıldı ({len(metin)} karakter)"

    def tus(self, kombinasyon):
        # uiautomation'ın keybd_event'i Alt+F4 gibi kombinasyonlarda çalışmadı; pywinauto SendInput kullanıyor.
        from pywinauto import keyboard
        parcalar = [p.strip().lower() for p in kombinasyon.split("+") if p.strip()]
        if not parcalar:
            raise Durdu("boş tuş")
        adlar = []
        for p in parcalar:
            if p in PW_TUS:
                adlar.append(PW_TUS[p])
            elif len(p) == 1:
                adlar.append(None if p.isalnum() else p)
            else:
                raise Durdu(f"bilinmeyen tuş: {p}")
        dizi = ""
        for p, ad in zip(parcalar[:-1], adlar[:-1]):
            dizi += "{%s down}" % (ad or "VK_" + p.upper())
        son, son_ad = parcalar[-1], adlar[-1]
        dizi += "{%s}" % son_ad if son_ad and len(son_ad) > 1 else ("{%s}" % son if not son.isalnum() else son)
        for p, ad in reversed(list(zip(parcalar[:-1], adlar[:-1]))):
            dizi += "{%s up}" % (ad or "VK_" + p.upper())
        self.kendi_tusum = True
        try:
            keyboard.send_keys(dizi, pause=0.02)
        finally:
            time.sleep(0.03)
            self.kendi_tusum = False
        return f"tuş {kombinasyon}"

    def kaydir(self, x, y, miktar):
        self._git(x, y)
        if miktar > 0:
            auto.WheelDown(wheelTimes=int(miktar), interval=0.02, waitTime=0)
        else:
            auto.WheelUp(wheelTimes=int(-miktar), interval=0.02, waitTime=0)
        return f"kaydırıldı {miktar}"

    def ac(self, hedef):
        # Arka plan süreci (MCP sunucusu) açtığı pencereyi Windows öne getirmez; yeni pencereyi bulup biz getiriyoruz.
        once = {h for h, _ in ust_pencereler()}
        os.startfile(hedef)
        t0 = time.time()
        while time.time() - t0 < 6:
            yeni = [(h, t) for h, t in ust_pencereler() if h not in once and t]
            if yeni:
                h, t = yeni[0]
                one_getir(h)
                return f"açıldı: {hedef} → '{t}' öne getirildi"
            time.sleep(0.05)
        return f"açıldı: {hedef} (yeni pencere görülmedi)"

    def _pencere_on(self, d):
        if d in G.on_pencere()[1].casefold():
            return True
        for h, t in ust_pencereler():  # açık ama arkada kalmışsa öne getir
            if d in t.casefold():
                one_getir(h)
                return d in G.on_pencere()[1].casefold()
        return False

    # --- beklentiler ---
    def _kosul(self, b, t_bas=None):
        tur = b.get("tur")
        d = str(b.get("deger", "")).casefold()
        t_bas = t_bas or time.time()  # eylemden ÖNCEKİ an: hızlı değişim kaçmasın
        if tur == "pencere":
            return (lambda: self._pencere_on(d)), None
        if tur == "pencere_degil":
            return (lambda: d not in G.on_pencere()[1].casefold()), None
        if tur == "oge":
            return (lambda: self._oge_bul(b["deger"]) is not None), 0.25
        if tur == "oge_yok":
            return (lambda: self._oge_bul(b["deger"]) is None), 0.25
        if tur == "yazi":
            # Esnek karşılaştırma: boşluklar yok sayılır; sayılarda binlik/ondalık ayraçlar da
            # ("1.000" = "1,000" = "1000" = "1 000"). Türkçe uygulamalar sayıyı ayraçlı gösteriyor.
            def _sade(m, sayi):
                m = "".join(m.casefold().split())
                return m.replace(".", "").replace(",", "") if sayi else m
            sayi_mi = any(ch.isdigit() for ch in d)
            aranan = _sade(d, sayi_mi)

            def _yazi():
                s = self.g.anlik()
                return any(aranan in _sade(m, sayi_mi) for m, _ in G.ocr(s[2])) if s else False
            return _yazi, 0.5
        if tur == "degisim":
            return (lambda: self.g.degisti_mi(t_bas)), None
        if tur == "sakin":
            ms = int(b.get("ms", 300))
            return (lambda: self.g.sakin_mi(ms)), None
        raise Durdu(f"bilinmeyen beklenti: {tur}")

    def uygula(self, a):
        e = a.get("eylem")
        if e == "tikla":
            return self.tikla(a["x"], a["y"], a.get("cift", False), a.get("sag", False))
        if e == "oge_tikla":
            return self.oge_tikla(a["ad"], a.get("tur"), a.get("cift", False), a.get("sag", False))
        if e == "yaz":
            return self.yaz(a["metin"])
        if e == "tus":
            return self.tus(a["kombinasyon"])
        if e == "kaydir":
            return self.kaydir(a["x"], a["y"], a.get("miktar", 3))
        if e == "ac":
            return self.ac(a["hedef"])
        if e == "bekle_sn":
            time.sleep(float(a.get("sn", 1)))
            return f"{a.get('sn', 1)} sn beklendi"
        raise Durdu(f"bilinmeyen eylem: {e}")

    def onay_al(self, soru, sure_sn=None):
        """Kullanıcıya Evet/Hayır sorar. "evet", "hayir" ya da "zaman_asimi" döner.
        Süre dolarsa pencere kendiliğinden kapanır ve cevap HAYIR sayılır (güvenli taraf)."""
        if sure_sn is None:
            sure_sn = float(os.environ.get("CANLI_GOZ_ONAY_SN", "60"))
        MB_YESNO, MB_ICONQUESTION, MB_TOPMOST, MB_SETFOREGROUND = 0x4, 0x20, 0x40000, 0x10000
        metin = f"{soru}\n\nOnaylıyor musun?\n({int(sure_sn)} sn içinde cevap gelmezse HAYIR sayılır.)"
        # MessageBoxTimeoutW: belgelenmemiş ama Windows XP'den beri user32'de; süre dolunca 32000 döner.
        f = user32.MessageBoxTimeoutW
        f.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_ushort,
                      ctypes.c_uint]
        f.restype = ctypes.c_int
        r = f(None, metin, "Canlı göz — onay", MB_YESNO | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND,
              0, int(sure_sn * 1000))
        if r == 6:
            return "evet"
        if r == 32000:
            return "zaman_asimi"
        return "hayir"

    def calistir(self, adimlar):
        """Adımları izleyerek uygular. (rapor_satirlari, basarili, t_bas) döner."""
        t_bas = time.time()
        self.beklenen_imlec = None
        rapor = []
        for i, a in enumerate(adimlar, 1):
            t_a = time.time()
            onay_notu = ""
            try:
                neden = self.devralindi()
                if neden:
                    raise Durdu(neden)
                if a.get("onay"):
                    t_onay = time.time()
                    aht = self.ahtapot()
                    if aht:
                        aht.goster("onay")  # turuncu çerçeve: senden cevap bekliyor
                    try:
                        cevap = self.onay_al(a["onay"], a.get("onay_sure"))
                    finally:
                        if aht:
                            aht.goster("calisiyor")
                    if cevap == "zaman_asimi":
                        raise Durdu(f"onay {time.time() - t_onay:.0f} sn içinde gelmedi; adım YAPILMADI "
                                    "(kullanıcı başında olmayabilir)")
                    if cevap != "evet":
                        raise Durdu("kullanıcı onay vermedi; adım YAPILMADI")
                    onay_notu = f" [onay {time.time() - t_onay:.1f} sn]"
                    self.beklenen_imlec = None  # onay penceresi için fare kullanılmış olabilir
                    t_a = time.time()  # bekleme süresi adımın süresine sayılmasın
                ozet = self.uygula(a) + onay_notu
                b = a.get("bekle") or {"tur": "sakin", "ms": 250, "sure": 3}
                kosul, aralik = self._kosul(b, t_a)
                ok, gecen = self.g.bekle(kosul, float(b.get("sure", 6)), iptal=self.devralindi, aralik=aralik)
                if isinstance(ok, str):
                    raise Durdu(ok)
                ms = int((time.time() - t_a) * 1000)
                if not ok:
                    rapor.append(f"{i}. {ozet} → BEKLENEN OLMADI: {b} ({ms} ms, t+{t_a - t_bas:.2f}s)")
                    return rapor, False, t_bas
                rapor.append(f"{i}. {ozet} → tamam [{b.get('tur')}] ({ms} ms, t+{t_a - t_bas:.2f}s)")
            except Durdu as d:
                rapor.append(f"{i}. DURDU: {d} (t+{t_a - t_bas:.2f}s)")
                return rapor, False, t_bas
            except Exception as ex:
                rapor.append(f"{i}. HATA: {type(ex).__name__}: {ex} (t+{t_a - t_bas:.2f}s)")
                return rapor, False, t_bas
        return rapor, True, t_bas

    # --- ekranın yazıyla özeti ---
    def ogeler(self, en_fazla=80, zaman_siniri=1.5):
        kok = auto.ControlFromHandle(user32.GetForegroundWindow())
        liste = []
        if not kok:
            return liste
        t0 = time.time()
        for c, derinlik in auto.WalkControl(kok, includeTop=False, maxDepth=10):
            if time.time() - t0 > zaman_siniri or len(liste) >= en_fazla:
                break
            try:
                if c.ControlTypeName not in ETKILESIMLI or c.IsOffscreen:
                    continue
                ad = c.Name
                r = c.BoundingRectangle
                if r.width() <= 0 or r.height() <= 0:
                    continue
                x, y = self.g.goruntuye((r.left + r.right) // 2, (r.top + r.bottom) // 2)
                if not (0 <= x < self.g.gw and 0 <= y < self.g.gh):
                    continue
                deger = ""
                if c.ControlTypeName in ("EditControl", "DocumentControl", "ComboBoxControl"):
                    try:
                        deger = c.GetValuePattern().Value[:60]
                    except Exception:
                        pass
                liste.append((c.ControlTypeName.replace("Control", ""), ad[:60], x, y, deger))
            except Exception:
                continue
        return liste
