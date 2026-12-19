"""Octodive ayarları: %LOCALAPPDATA%\\octodive\\ayarlar.json (ayarlar sayfası yazar, her süreç okur).

Değişiklik dosyaya yazılır; açık süreçler (sesli sunucu, MCP sunucuları) dosyanın değiştiğini
en geç ~1 sn içinde görür. Dosya yoksa ortam değişkenleri (OCTODIVE_*) ya da varsayılanlar geçer.
"""
import ctypes
import json
import os
import threading
import time

VERI = os.environ.get("OCTODIVE_VERI") or os.path.join(os.environ.get("LOCALAPPDATA", "."), "octodive")
DOSYA = os.path.join(VERI, "ayarlar.json")

# Octodive'ın konuşabileceği diller. "ses": Windows ses adının dil kodu öneki.
DILLER = {
    "tr": {"ad": "Türkçe", "claude": "Türkçe", "hazir": "Hazırım.", "anlamadim": "Anlayamadım, bir daha söyler misin?",
           "sorun": "Bir sorun çıktı, komutu yapamadım.", "tamam": "Tamam.",
           "ipucu": "Not Defteri'ni aç, Hesap Makinesi, pencereyi kapat, tıkla, yaz, kaydet, Chrome, Excel, Word, dosya, klasör, ekran."},
    "en": {"ad": "English", "claude": "English", "hazir": "Ready.", "anlamadim": "Sorry, I didn't catch that. Could you say it again?",
           "sorun": "Something went wrong, I couldn't do that.", "tamam": "Done.",
           "ipucu": "Open Notepad, Calculator, close the window, click, type, save, Chrome, Excel, Word, file, folder, screen."},
    "de": {"ad": "Deutsch", "claude": "Deutsch", "hazir": "Bereit.", "anlamadim": "Das habe ich nicht verstanden. Bitte noch einmal.",
           "sorun": "Etwas ist schiefgelaufen.", "tamam": "Erledigt.",
           "ipucu": "Öffne den Editor, Rechner, Fenster schließen, klicken, schreiben, speichern, Chrome, Excel, Word, Datei, Ordner."},
    "fr": {"ad": "Français", "claude": "français", "hazir": "Prêt.", "anlamadim": "Je n'ai pas compris, pouvez-vous répéter ?",
           "sorun": "Un problème est survenu.", "tamam": "C'est fait.",
           "ipucu": "Ouvre le Bloc-notes, Calculatrice, ferme la fenêtre, clique, écris, enregistre, Chrome, Excel, Word, fichier, dossier."},
    "es": {"ad": "Español", "claude": "español", "hazir": "Listo.", "anlamadim": "No te he entendido, ¿puedes repetirlo?",
           "sorun": "Algo salió mal.", "tamam": "Hecho.",
           "ipucu": "Abre el Bloc de notas, Calculadora, cierra la ventana, haz clic, escribe, guarda, Chrome, Excel, Word, archivo, carpeta."},
    "it": {"ad": "Italiano", "claude": "italiano", "hazir": "Pronto.", "anlamadim": "Non ho capito, puoi ripetere?",
           "sorun": "Qualcosa è andato storto.", "tamam": "Fatto.",
           "ipucu": "Apri il Blocco note, Calcolatrice, chiudi la finestra, clicca, scrivi, salva, Chrome, Excel, Word, file, cartella."},
    "ru": {"ad": "Русский", "claude": "русском языке", "hazir": "Готов.", "anlamadim": "Не расслышал, повторите, пожалуйста.",
           "sorun": "Что-то пошло не так.", "tamam": "Готово.",
           "ipucu": "Открой Блокнот, Калькулятор, закрой окно, нажми, напиши, сохрани, Chrome, Excel, Word, файл, папка."},
    "ar": {"ad": "العربية", "claude": "العربية", "hazir": "جاهز.", "anlamadim": "لم أفهم، هل يمكنك الإعادة؟",
           "sorun": "حدثت مشكلة.", "tamam": "تم.",
           "ipucu": "افتح المفكرة، الآلة الحاسبة، أغلق النافذة، انقر، اكتب، احفظ، Chrome، Excel، Word، ملف، مجلد."},
}

KOSELER = ("sag-ust", "sol-ust", "sag-alt", "sol-alt")

# Whisper'ın dinleyebildiği diller: bilgisayarda bu dillerden birinde ses yüklüyse o dil de seçilebilir
WHISPER_DILLERI = set(
    "af am ar as az ba be bg bn bo br bs ca cs cy da de el en es et eu fa fi fo fr gl gu ha haw he hi hr ht hu "
    "hy id is it ja jw ka kk km kn ko la lb ln lo lt lv mg mi mk ml mn mr ms mt my ne nl nn no oc pa pl ps pt ro "
    "ru sa sd si sk sl sn so sq sr su sv sw ta te tg th tk tl tr tt uk ur uz vi yi yo zh yue".split())
# Windows dil kodu → Whisper kodu (farklı olanlar)
WIN_WHISPER = {"nb": "no", "iw": "he", "fil": "tl", "jv": "jw"}


def whisper_kodu(windows_dili):
    """'nb-NO' → 'no', 'zh-CN' → 'zh'; Whisper desteklemiyorsa None."""
    k = (windows_dili or "").lower().split("-")[0]
    k = WIN_WHISPER.get(k, k)
    return k if k in WHISPER_DILLERI else None


def _yerel_ad(kod, tur):
    b = ctypes.create_unicode_buffer(85)
    try:
        if ctypes.windll.kernel32.GetLocaleInfoEx(kod, tur, b, 85):
            return b.value
    except Exception:
        pass
    return None


def dil_bilgisi(kod):
    """Bir dilin metinleri. Listede olmayan diller (ör. Japonca) için ad Windows'tan,
    sabit cümleler İngilizceden alınır; Claude'un cevabı yine o dilde olur."""
    if kod in DILLER:
        return dict(DILLER[kod], kod=kod)
    win = {"no": "nb", "jw": "jv", "tl": "fil"}.get(kod, kod)
    yerel = _yerel_ad(win, 0x04) or kod  # LOCALE_SNATIVELANGUAGENAME
    ingilizce = _yerel_ad(win, 0x1001) or kod  # LOCALE_SENGLISHLANGUAGENAME
    d = dict(DILLER["en"], ad=yerel[:1].upper() + yerel[1:], claude=ingilizce, ipucu="", kod=kod)
    return d


def _varsayilan():
    e = os.environ.get
    return {
        "hep_gorunsun": e("OCTODIVE_HEP_GORUNSUN", "1") != "0",
        "uyku_dk": round(float(e("OCTODIVE_UYKU_SN", "180")) / 60, 1),
        "kose": e("OCTODIVE_KOSE", "sag-ust"),
        "boy": int(e("OCTODIVE_KOSE_BOY", "110")),
        "dil": e("OCTODIVE_DIL", "tr"),
        "sesli_komut": e("OCTODIVE_SES", "1") != "0",
        "sesli_cevap": True,
        "ses": "",  # Windows sesinin adı; boş = o dil için otomatik seç
        "sayfa_dili": "",  # ayarlar sayfasının dili; boş = tarayıcının dili (desteklenmiyorsa Türkçe)
    }


def _temizle(d):
    v = _varsayilan()
    out = dict(v)
    for k, deger in (d or {}).items():
        if k not in v:
            continue
        try:
            if isinstance(v[k], bool):
                deger = bool(deger)
            elif isinstance(v[k], int):
                deger = int(deger)
            elif isinstance(v[k], float):
                deger = float(deger)
            else:
                deger = str(deger)
        except (TypeError, ValueError):
            continue
        out[k] = deger
    out["uyku_dk"] = min(120.0, max(0.5, out["uyku_dk"]))
    out["boy"] = min(220, max(70, out["boy"]))
    if out["kose"] not in KOSELER:
        out["kose"] = v["kose"]
    if out["sayfa_dili"] not in DILLER:
        out["sayfa_dili"] = ""
    if out["dil"] not in DILLER and out["dil"] not in WHISPER_DILLERI:
        out["dil"] = "tr"
    return out


_kilit = threading.Lock()
_onbellek = {"t": 0.0, "mtime": None, "veri": None}


def hepsi():
    """Güncel ayarlar (dosya en çok saniyede bir yoklanır)."""
    with _kilit:
        simdi = time.time()
        if _onbellek["veri"] is not None and simdi - _onbellek["t"] < 1.0:
            return dict(_onbellek["veri"])
        _onbellek["t"] = simdi
        try:
            mt = os.path.getmtime(DOSYA)
        except OSError:
            mt = None
        if _onbellek["veri"] is None or mt != _onbellek["mtime"]:
            veri = {}
            if mt is not None:
                try:
                    with open(DOSYA, encoding="utf-8") as f:
                        veri = json.load(f)
                except Exception:
                    veri = {}
            _onbellek["veri"], _onbellek["mtime"] = _temizle(veri), mt
        return dict(_onbellek["veri"])


def al(ad):
    return hepsi()[ad]


def kaydet(yeni):
    """Verilen anahtarları günceller, dosyaya yazar ve temizlenmiş ayarları döndürür."""
    d = hepsi()
    d.update(yeni or {})
    d = _temizle(d)
    os.makedirs(VERI, exist_ok=True)
    gecici = DOSYA + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(gecici, DOSYA)
    with _kilit:
        _onbellek.update(t=0.0, mtime=None, veri=None)
    return hepsi()


def dil():
    """Seçili dilin metinleri (+ "kod")."""
    return dil_bilgisi(al("dil"))
