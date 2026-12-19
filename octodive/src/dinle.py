"""Sesli komut: Sağ Ctrl'e BASILI TUTARKEN konuş, bırakınca komut Claude'a gider.

- Mikrofon yalnızca tuş basılıyken açıktır.
- Sağ Ctrl başka bir tuşla birlikte (Ctrl+C gibi) ya da çok kısa basılırsa yok sayılır.
- Konuşma yerelde yazıya çevrilir (ses.py, Whisper); cevap Windows'un Türkçe sesiyle okunur.
- Köşedeki ahtapot: yeşil dalga = dinliyor, "…" = düşünüyor; Claude işe başlayınca onunki görünür.
Ortam: OCTODIVE_SES_TUSU (sanal tuş kodu, varsayılan 0xA3 = Sağ Ctrl),
       OCTODIVE_SES_KAYDET=1 (kayıtları %LOCALAPPDATA%\\octodive\\ses_kayit'e yazar; deneme için).
"""
import ctypes
import json
import os
import re
import threading
import time
import wave

import numpy as np

import ayarlar
import ses

user32 = ctypes.windll.user32
TUS = int(os.environ.get("OCTODIVE_SES_TUSU", "0xA3"), 16)
EN_KISA = 0.4   # sn; daha kısa basış komut sayılmaz
EN_UZUN = 30    # sn; en uzun konuşma
GOSTER_SONRA = 0.25  # sn; Ctrl kısayollarında ahtapot boşuna yanıp sönmesin
VERI = os.environ.get("OCTODIVE_VERI") or os.path.join(os.environ["LOCALAPPDATA"], "octodive")
GUNLUK = os.path.join(VERI, "ses_gunlugu.jsonl")
KAYIT_KLASORU = os.path.join(VERI, "ses_kayit")
KAYDET = os.environ.get("OCTODIVE_SES_KAYDET") == "1"

_CTRL = {0x11, 0xA2, 0xA3, TUS}
DIGER_TUSLAR = [1, 2, 4] + [v for v in range(0x08, 0xFF) if v not in _CTRL]


def _basili(vk):
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def _baska_tus():
    return any(user32.GetAsyncKeyState(v) & 0x8000 for v in DIGER_TUSLAR)


def konusma_metni(sonuc: str) -> str:
    """Claude'un cevabını sesli okunacak kısa metne çevirir (Markdown, kod, adres yok; en çok 2 cümle)."""
    tamam = ayarlar.dil()["tamam"]
    if not sonuc:
        return tamam
    s = re.sub(r"```.*?```", " ", sonuc, flags=re.S)
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"[`*_#>|]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    cumleler = re.split(r"(?<=[.!?])\s+", s)
    kisa = " ".join(cumleler[:2])
    return (kisa[:220].rsplit(" ", 1)[0] + "…") if len(kisa) > 220 else (kisa or tamam)


def dil_notu():
    """Claude'a cevabı seçili dilde vermesini söyleyen kısa ön ek (Türkçe'de gerek yok)."""
    d = ayarlar.dil()
    return "" if d["kod"] == "tr" else f"[Cevabını yalnızca {d['claude']} dilinde, düz ve kısa yaz.] "


class Dinleyici:
    def __init__(self, komut, ahtapot=None):
        """komut(metin) -> {"sonuc": ..., ...} (kalici.Yonetici.komut)."""
        self.komut = komut
        self.mesgul = False
        self.ahtapot = ahtapot
        if self.ahtapot is None:
            try:
                import kose
                self.ahtapot = kose.kose()
                self.ahtapot.yol_ver = True
            except Exception:
                self.ahtapot = None
        threading.Thread(target=ses.model, daemon=True).start()  # modeli önceden yükle
        threading.Thread(target=self._dongu, daemon=True, name="dinle").start()

    def _aht(self, durum=None):
        if not self.ahtapot:
            return
        if durum:
            self.ahtapot.goster(durum)
        else:
            self.ahtapot.gizle(0)

    def _dongu(self):
        while True:
            time.sleep(0.02)
            if not _basili(TUS):
                continue
            if not ayarlar.al("sesli_komut"):  # ayarlardan kapatılmış
                while _basili(TUS):
                    time.sleep(0.05)
                continue
            if self.mesgul:  # önceki iş sürüyor: bırakılana kadar bekle
                while _basili(TUS):
                    time.sleep(0.02)
                continue
            try:
                x = self._kaydet()
                if x is not None:
                    self._isle(x)
            except Exception as e:
                print(f"[ses] hata: {type(e).__name__}: {e}", flush=True)
                self._aht()

    def _kaydet(self):
        import sounddevice as sd
        parcalar = []
        akis = sd.InputStream(samplerate=ses.ORNEK, channels=1, dtype="float32",
                              callback=lambda veri, n, t, d: parcalar.append(veri[:, 0].copy()))
        akis.start()
        t0 = time.time()
        iptal = False
        gosterildi = None
        while _basili(TUS):
            if _baska_tus():
                iptal = True
                break
            gecen = time.time() - t0
            if gosterildi is None and gecen > GOSTER_SONRA:
                gosterildi = gecen
                self._aht("dinliyor")
                ses.bip(True)
            if gecen > EN_UZUN:
                break
            time.sleep(0.015)
        sure = time.time() - t0
        akis.stop()
        akis.close()
        while _basili(TUS):  # kısayolsa Ctrl bırakılana kadar bekle
            time.sleep(0.02)
        if iptal or sure < EN_KISA or not parcalar:
            self._aht()
            return None
        ses.bip(False)
        x = np.concatenate(parcalar)
        if gosterildi is not None:  # başlangıç bipini kayıttan sil
            a = max(0, int((gosterildi - 0.02) * ses.ORNEK))
            x[a:a + int(0.2 * ses.ORNEK)] = 0
        return x

    def _isle(self, x):
        self._aht("dusunuyor")
        metin, stt_sn = ses.yaziya_cevir(x)
        kayit = {"t": round(time.time(), 2), "ses_sn": round(len(x) / ses.ORNEK, 2),
                 "stt_sn": round(stt_sn, 2), "metin": metin, "model": ses.MODEL}
        if KAYDET:
            os.makedirs(KAYIT_KLASORU, exist_ok=True)
            yol = os.path.join(KAYIT_KLASORU, time.strftime("%Y%m%d-%H%M%S") + ".wav")
            with wave.open(yol, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(ses.ORNEK)
                w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
            kayit["wav"] = yol
        if not metin:
            print("[ses] anlaşılmadı", flush=True)
            self._gunluk(kayit)
            self._soyle(ayarlar.dil()["anlamadim"])
            return
        print(f'[ses] "{metin}" (yazıya çevirme {stt_sn:.1f} sn)', flush=True)
        self.mesgul = True
        t = time.time()
        try:
            r = self.komut(dil_notu() + metin)
        except Exception as e:
            r = {"sonuc": None, "hata": f"{type(e).__name__}: {e}"}
        finally:
            self.mesgul = False
        kayit.update({"komut_sn": round(time.time() - t, 2), "sonuc": r.get("sonuc"), "hata": r.get("hata")})
        self._gunluk(kayit)
        if r.get("hata") and not r.get("sonuc"):
            self._soyle(ayarlar.dil()["sorun"])
        else:
            self._soyle(konusma_metni(r.get("sonuc")))

    def _soyle(self, metin):
        """Cevabı okur; okurken ahtapot görünür kalır ve ağzı sese göre açılıp kapanır."""
        import winsound
        try:
            veri = ses.wav_yap(metin) if ayarlar.al("sesli_cevap") else None
            if not veri:  # sesli cevap kapalı ya da bu dilde Windows sesi yok
                print(f"[ses] cevap (okunmadı): {metin}", flush=True)
                return
            if self.ahtapot:
                zarf, adim = ses.zarf(veri)
                self.ahtapot.agiz = (time.time(), zarf, adim)
                self.ahtapot.goster("konusuyor")
            winsound.PlaySound(veri, winsound.SND_MEMORY)  # bitene kadar bekler
        finally:
            if self.ahtapot:
                self.ahtapot.agiz = None
            self._aht()

    @staticmethod
    def _gunluk(kayit):
        try:
            with open(GUNLUK, "a", encoding="utf-8") as f:
                f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        except Exception:
            pass
