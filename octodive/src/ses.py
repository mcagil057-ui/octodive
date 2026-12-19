"""Ses: konuşmayı yazıya çevirme (yerel Whisper) ve sesli cevap (Windows'un sesleri).

Dil ayarlar sayfasından seçilir (ayarlar.dil()): Whisper o dilde dinler, cevap o dilin Windows sesiyle
okunur. Ses önce Windows OneCore seslerinde (ör. Tolga), yoksa klasik SAPI seslerinde (ör. Zira) aranır.

İnternet ya da API anahtarı gerekmez. Whisper modeli ilk kullanımda bir kez indirilir
(Hugging Face önbelleği); sonra çevrimdışı çalışır.
"""
import asyncio
import io
import os
import threading
import time
import wave
import winsound

import numpy as np

import ayarlar

MODEL = os.environ.get("OCTODIVE_WHISPER", "small")
ORNEK = 16000  # Whisper 16 kHz mono ister
PENCERE_SN = float(os.environ.get("OCTODIVE_PENCERE_SN", "10"))  # kodlayıcıya verilen en kısa pencere

_model = None
_model_kilit = threading.Lock()

_tok = None
_tok_dil = None


def _tokenizer():
    """Seçili dile göre Whisper tokenizer'ı (dil değişince yeniden kurulur)."""
    global _tok, _tok_dil
    dil = ayarlar.al("dil")
    if _tok is None or _tok_dil != dil:
        from faster_whisper.tokenizer import Tokenizer
        _tok = Tokenizer(model().hf_tokenizer, True, task="transcribe", language=dil)
        _tok_dil = dil
    return _tok


def model():
    global _model, _tok
    with _model_kilit:
        if _model is None:
            from faster_whisper import WhisperModel
            _model = WhisperModel(MODEL, device="cpu", compute_type="int8",
                                  cpu_threads=max(2, (os.cpu_count() or 4)))
        return _model


def sessizligi_kirp(x: np.ndarray, pay=0.4):
    """Baştaki ve sondaki sessizliği atar (30 ms'lik enerji pencereleri)."""
    n = int(0.03 * ORNEK)
    if len(x) < n * 3:
        return x
    k = len(x) // n
    enerji = np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(axis=1))
    esik = max(0.006, float(np.percentile(enerji, 20)) * 2.5)
    ses_var = np.where(enerji > esik)[0]
    if len(ses_var) == 0:
        return x[:0]
    bas = max(0, ses_var[0] * n - int(pay * ORNEK))
    son = min(len(x), (ses_var[-1] + 1) * n + int(pay * ORNEK))
    return x[bas:son]


def _tekrari_kes(metin: str) -> str:
    """Whisper kısa pencerede bazen aynı cümleyi tekrar tekrar yazar: ilk tekrarda kes.
    Hem ". " hem ", " ile ayrılan tekrarları yakalar ("YouTube'u aç, YouTube'u aç, ...")."""
    import re
    metin = metin.strip()
    for i in range(len(metin)):  # en az 8 harflik bir parça hemen ardından yinelenirse orada kes
        for L in range(8, (len(metin) - i) // 2 + 1):
            parca = metin[i:i + L]
            if metin[i + L:].lstrip(",.!? ").startswith(parca):
                metin = metin[:i + L].rstrip(",;: ")
                break
        else:
            continue
        break
    cumleler = re.split(r"(?<=[.!?])\s+", metin.strip())
    kalan = []
    for c in cumleler:
        if c and c in kalan:
            break
        kalan.append(c)
    return " ".join(kalan).strip()


def yaziya_cevir(ses: np.ndarray):
    """ses: 16 kHz mono float32. (metin, saniye) döner.

    faster-whisper sesi her zaman 30 sn'ye doldurur; bu dizüstünde kodlayıcı ~7 sn sürer.
    Burada pencere = sesin uzunluğu + 1 sn, ama en az PENCERE_SN. Kullanıcının gerçek kayıtlarında
    (19.12): yalnız ses+1 sn hızlı ama "ve merhaba" → "Vimer, Habay"; en az 10 sn ile üçü de doğru
    (small ~2,5–4 sn); 30 sn ile de doğru ama ~10 sn, kısa kayıtta "İzlediğiniz için teşekkürler" uyduruyor.
    """
    import ctranslate2
    t = time.time()
    ses = sessizligi_kirp(ses)
    if len(ses) < 0.3 * ORNEK:
        return "", time.time() - t
    m = model()
    tok = _tokenizer()
    ipucu = ayarlar.dil()["ipucu"]
    f = m.feature_extractor(ses)
    n = min(3000, max(f.shape[1] + 100, int(PENCERE_SN * 100)))
    n += n % 2
    p = np.zeros((f.shape[0], n), np.float32)
    p[:, :min(n, f.shape[1])] = f[:, :n]
    istem = ([tok.sot_prev] + tok.encode(" " + ipucu) if ipucu else []) + list(tok.sot_sequence) + [tok.no_timestamps]
    # max_length istemi (ipucu) de sayar: üstüne sesin süresine göre pay ekle (tekrar döngüsünü de sınırlar)
    uz = min(440, len(istem) + int(len(ses) / ORNEK * 10) + 20)
    r = m.model.generate(ctranslate2.StorageView.from_array(p[None]), [istem], beam_size=1,
                         max_length=uz, suppress_blank=True)
    metin = tok.decode([i for i in r[0].sequences_ids[0] if i < tok.eot]).strip()
    return _tekrari_kes(metin), time.time() - t


# --- sesli cevap: Windows sesleri (OneCore, yoksa SAPI) ---
def sesler():
    """Yüklü Windows sesleri: [{"ad", "dil" (ör. "tr-TR"), "tur": "onecore"|"sapi"}]."""
    out = []
    try:
        from winsdk.windows.media.speechsynthesis import SpeechSynthesizer
        for v in SpeechSynthesizer.all_voices:
            out.append({"ad": v.display_name, "dil": v.language, "tur": "onecore"})
    except Exception:
        pass
    try:
        import locale
        import comtypes
        import comtypes.client as cc
        comtypes.CoInitialize()
        sp = cc.CreateObject("SAPI.SpVoice")
        for tok in sp.GetVoices():
            kod = tok.GetAttribute("Language").split(";")[0]
            dil = locale.windows_locale.get(int(kod, 16), "").replace("_", "-")
            ad = tok.GetDescription()
            if not any(s["ad"].split()[-1] in ad for s in out):  # aynı ses iki yerde görünmesin
                out.append({"ad": ad, "dil": dil, "tur": "sapi"})
    except Exception:
        pass
    return out


def ses_sec(dil=None):
    """Seçili dil için yüklü ses (yoksa None). Ayarlarda o dilden bir ses seçilmişse o."""
    a = ayarlar.hepsi()
    dil = (dil or a["dil"]).lower()
    adaylar = [s for s in sesler() if ayarlar.whisper_kodu(s["dil"]) == dil]
    adaylar.sort(key=lambda s: s["tur"] != "onecore")  # OneCore sesleri daha doğal
    for s in adaylar:
        if s["ad"] == a["ses"]:
            return s
    return adaylar[0] if adaylar else None


def _onecore(metin, ad):
    from winsdk.windows.media.speechsynthesis import SpeechSynthesizer
    from winsdk.windows.storage.streams import DataReader

    async def _is():
        s = SpeechSynthesizer()
        for v in SpeechSynthesizer.all_voices:
            if v.display_name == ad:
                s.voice = v
                break
        akis = await s.synthesize_text_to_stream_async(metin)
        boy = akis.size
        okuyucu = DataReader(akis.get_input_stream_at(0))
        await okuyucu.load_async(boy)
        tampon = bytearray(boy)
        okuyucu.read_bytes(tampon)
        return bytes(tampon)

    return asyncio.run(_is())


def _sapi(metin, ad):
    import comtypes
    import comtypes.client as cc
    comtypes.CoInitialize()
    sp = cc.CreateObject("SAPI.SpVoice")
    for tok in sp.GetVoices():
        if tok.GetDescription() == ad:
            sp.Voice = tok
            break
    akis = cc.CreateObject("SAPI.SpMemoryStream")
    bicim = cc.CreateObject("SAPI.SpAudioFormat")
    bicim.Type = 22  # SAFT22kHz16BitMono
    akis.Format = bicim
    sp.AudioOutputStream = akis
    sp.Speak(metin)
    ham = bytes(akis.GetData())
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(ham)
    return b.getvalue()


def _sentezle(metin: str):
    """Seçili dilin sesiyle WAV baytları; o dilde ses yüklü değilse None."""
    s = ses_sec()
    if not s:
        return None
    return (_onecore if s["tur"] == "onecore" else _sapi)(metin, s["ad"])


def wav_yap(metin: str) -> bytes:
    return _sentezle(metin)


def _cal(veri: bytes, bekle: bool):
    if bekle:
        winsound.PlaySound(veri, winsound.SND_MEMORY)
    else:  # SND_MEMORY + SND_ASYNC desteklenmiyor; ayrı iş parçacığında çal
        threading.Thread(target=winsound.PlaySound, args=(veri, winsound.SND_MEMORY), daemon=True).start()


def zarf(veri: bytes, adim=0.04):
    """WAV baytlarından ağız açıklığı dizisi (0..1, her `adim` sn için bir değer)."""
    with wave.open(io.BytesIO(veri)) as w:
        sr, kanal, gen = w.getframerate(), w.getnchannels(), w.getsampwidth()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16 if gen == 2 else np.int32).astype(np.float32)
    if kanal > 1:
        x = x.reshape(-1, kanal).mean(axis=1)
    n = max(1, int(sr * adim))
    k = len(x) // n
    if k == 0:
        return np.zeros(1), adim
    e = np.sqrt((x[:k * n].reshape(k, n) ** 2).mean(axis=1))
    tepe = float(np.percentile(e, 90)) or 1.0
    e = np.clip(e / tepe, 0, 1)
    e = np.convolve(e, [0.25, 0.5, 0.25], mode="same")  # titremesin
    e[e < 0.12] = 0
    return e, adim


def konus(metin: str, bekle=False):
    """Metni seçili dilin sesiyle okur (sesli cevap kapalıysa ya da ses yoksa okumaz)."""
    if metin and ayarlar.al("sesli_cevap"):
        veri = _sentezle(metin)
        if veri:
            _cal(veri, bekle)


def _ton(frekanslar, sure=0.07, ses_duzeyi=0.25) -> bytes:
    """Kısa, yumuşak bip(ler): dinleme başladı / bitti işareti."""
    parcalar = []
    for f in frekanslar:
        t = np.arange(int(sure * 22050)) / 22050
        zarf = np.minimum(1, np.minimum(t, sure - t) / 0.012)
        parcalar.append(np.sin(2 * np.pi * f * t) * zarf * ses_duzeyi)
    x = (np.concatenate(parcalar) * 32767).astype(np.int16)
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(x.tobytes())
    return b.getvalue()


BASLA_TONU = _ton([660, 880])
BITIR_TONU = _ton([880, 660])


def bip(baslangic=True):
    _cal(BASLA_TONU if baslangic else BITIR_TONU, False)


def wav_oku(veri: bytes) -> np.ndarray:
    """WAV baytlarını 16 kHz mono float32'ye çevirir (deneme için)."""
    with wave.open(io.BytesIO(veri)) as w:
        sr, kanal, gen = w.getframerate(), w.getnchannels(), w.getsampwidth()
        ham = w.readframes(w.getnframes())
    x = np.frombuffer(ham, dtype=np.int16 if gen == 2 else np.int32).astype(np.float32)
    x /= 32768.0 if gen == 2 else 2147483648.0
    if kanal > 1:
        x = x.reshape(-1, kanal).mean(axis=1)
    return yeniden_ornekle(x, sr)


def yeniden_ornekle(x: np.ndarray, sr: int) -> np.ndarray:
    if sr == ORNEK:
        return x.astype(np.float32)
    n = int(len(x) * ORNEK / sr)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)
