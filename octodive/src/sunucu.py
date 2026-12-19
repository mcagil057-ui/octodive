"""Octodive MCP sunucusu: Claude Code'a "iş yaparken ekranı görme" yeteneği verir."""
import asyncio
import concurrent.futures
import json
import os
import time

from mcp.server.mcpserver import MCPServer, Image

import goz as G

TALIMAT = """Bu sunucu ekranı saniyede ~10 kare sürekli izler; son 30 saniyeyi bellekte tutar.
Koordinatlar her zaman GÖRÜNTÜ koordinatıdır (resimlerdeki piksel; ekran 1280 genişliğe küçültülmüş).
Çalışma biçimi:
1) ekran_durumu ile bak (yazı: pencere, odak, tıklanabilir öğeler). Resim gerekirse goruntu=true.
2) yap ile bir grup adımı TEK SEFERDE gönder; her adıma 'bekle' beklentisi koy. Refleks programı adımları
   uygularken ekranı izler, beklenen olunca hemen sonraki adıma geçer, beklenmedik durumda durur.
   Dönüşte uygulama sırasında çekilmiş kareler gelir (kırmızı kutu = değişen yer, sarı halka = imleç).
3) Gönder/sil/satın al/paylaş gibi geri alınamaz adımlara 'onay' metni koy; kullanıcıya pencere açılır.
Öğe adı biliniyorsa koordinat yerine oge_tikla kullan. Kullanıcı fareyi oynatır ya da Esc'e basarsa her şey durur."""

sunucu = MCPServer("octodive", instructions=TALIMAT)
goz = G.Goz()
# göz ilk araç çağrısında başlar: bekleyen yedek oturum işlemciyi meşgul etmesin
_el = None


def _isci_baslat():
    import uiautomation as auto
    global _el
    _isci_baslat.init = auto.UIAutomationInitializerInThread()
    import el as E
    _el = E.El(goz)
    _el.ahtapot = lambda: _isci_ahtapot[0]


isci = concurrent.futures.ThreadPoolExecutor(1, initializer=_isci_baslat)
_isci_ahtapot = [None]  # el.py onay beklerken ahtapotu turuncuya çevirsin diye


_VERI = os.environ.get("OCTODIVE_VERI") or os.path.join(os.environ["LOCALAPPDATA"], "octodive")
os.makedirs(_VERI, exist_ok=True)
GUNLUK = os.path.join(_VERI, "arac_gunlugu.jsonl")


async def _isle(fn, *a):
    if not goz.calisiyor:
        goz.baslat()
        await asyncio.sleep(0.3)  # ilk kare gelsin
    ahtapot = None
    try:  # köşedeki ahtapot: Claude bilgisayarı kullanırken görünür; yoksa iş yine yapılır
        import kose
        import tepsi
        kose.DURDUR.clear()  # önceki "Şimdi durdur" yeni işi engellemesin
        ahtapot = kose.kose()
        tepsi.tepsi()  # görev çubuğu simgesi (bir kez)
        ahtapot.goster("calisiyor")
        _isci_ahtapot[0] = ahtapot
    except Exception:
        pass
    t0 = time.time()
    try:
        sonuc = await asyncio.get_running_loop().run_in_executor(isci, fn, *a)
    finally:
        if ahtapot:
            ahtapot.gizle(1.5)
    try:
        metin = next((s for s in sonuc if isinstance(s, str)), "")
        with open(GUNLUK, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(t0, 2), "arac": fn.__name__, "sn": round(time.time() - t0, 2),
                                "girdi": [x if not callable(x) else "" for x in a],
                                "cikti": metin[:600]}, ensure_ascii=False, default=str) + "\n")
    except Exception:
        pass
    return sonuc


def _olaylar_metni(olaylar, t_ref):
    return "\n".join(f"  t{t - t_ref:+.2f}s {tur}: {m}" for t, tur, m in olaylar) or "  (olay yok)"


def _klip_icerik(t0, t1, en_fazla, t_ref):
    ks, ol = goz.klip(t0, t1, en_fazla)
    icerik = [f"Olaylar:\n{_olaylar_metni(ol, t_ref)}\nKareler ({len(ks)}):"]
    for k in ks:
        icerik.append(Image(data=G.jpeg_etiketli(k, t_ref), format="jpeg"))
    return icerik


def _durum(goruntu, ogeler):
    _, baslik = G.on_pencere()
    satir = [f"Ön pencere: {baslik}", f"Görüntü boyutu: {goz.gw}x{goz.gh}"]
    with goz.cv:
        son_olay = list(goz.olaylar)[-5:]
        sakin_sn = time.time() - goz.son_degisim_t
    if sakin_sn <= 0.3:
        satir.append("Ekran şu an değişiyor.")
    elif goz.son_degisim_t <= getattr(goz, "baslama_t", 0):
        satir.append(f"Ekran izleme başladığından beri ({sakin_sn:.1f} sn) değişmedi.")
    else:
        satir.append(f"Ekran {sakin_sn:.1f} sn'dir durgun.")
    satir.append("Son olaylar:\n" + _olaylar_metni(son_olay, time.time()))
    if ogeler:
        ls = _el.ogeler()
        satir.append(f"Öğeler ({len(ls)}): tür | ad | x,y | değer")
        satir += [f"  {t} | {a} | {x},{y}" + (f" | {d}" if d else "") for t, a, x, y, d in ls]
    icerik = ["\n".join(satir)]
    if goruntu:
        s = goz.anlik()
        k = G.Kare(s[0], s[1], None, 0, goz.goruntuye(*G.imlec()), "simdi")
        icerik.append(Image(data=G.jpeg_etiketli(k, s[0]), format="jpeg"))
    return icerik


@sunucu.tool()
async def ekran_durumu(goruntu: bool = False, ogeler: bool = True) -> list:
    """Ekranın şu anki durumu: ön pencere, son olaylar ve tıklanabilir öğeler (ad + görüntü koordinatı).
    goruntu=true ise anlık kareyi de gönderir."""
    return await _isle(_durum, goruntu, ogeler)


def _yap(adimlar, kare_sayisi):
    rapor, ok, t_bas = _el.calistir(adimlar)
    t_bit = time.time()
    bas = ("TAMAM" if ok else "DURDU") + f" — {len(rapor)}/{len(adimlar)} adım, {t_bit - t_bas:.2f} sn"
    icerik = [bas + "\n" + "\n".join(rapor)]
    icerik += _klip_icerik(t_bas, t_bit, kare_sayisi if ok else max(kare_sayisi, 6), t_bas)
    return icerik


@sunucu.tool()
async def yap(adimlar: list[dict], kare_sayisi: int = 3) -> list:
    """Adımları sırayla uygular ve uygularken ekranı izler (refleks).
    Her adım: {"eylem": tikla|oge_tikla|yaz|tus|kaydir|ac|bekle_sn, ...parametreler,
               "bekle": {"tur": pencere|pencere_degil|oge|oge_yok|yazi|degisim|sakin, "deger": "...", "sure": 6},
               "onay": "kullanıcıya sorulacak metin (geri alınamaz adımlar için)", "onay_sure": 60}
    Onaya süre içinde cevap gelmezse HAYIR sayılır, adım yapılmaz.
    Parametreler: tikla{x,y,cift?,sag?} oge_tikla{ad,tur?} yaz{metin} tus{kombinasyon:"ctrl+s"}
                  kaydir{x,y,miktar} ac{hedef} bekle_sn{sn}.
    'bekle' yoksa ekran 250 ms durgunlaşana kadar beklenir.
    Dönüş: adım raporu (süreler), olay zaman çizelgesi ve uygulama SIRASINDA çekilmiş kareler."""
    return await _isle(_yap, adimlar, kare_sayisi)


@sunucu.tool()
async def klip(saniye: float = 5, en_fazla: int = 6) -> list:
    """Son N saniyede ekranda olanların kısa videosu: önemli kareler + olaylar (zamanlı)."""
    simdi = time.time()
    return await _isle(_klip_icerik, simdi - saniye, simdi, en_fazla, simdi)


def _bekle(tur, deger, sure):
    kosul, aralik = _el._kosul({"tur": tur, "deger": deger})
    t0 = time.time()
    ok, gecen = goz.bekle(kosul, sure, iptal=_el.devralindi, aralik=aralik)
    durum = "OLDU" if ok is True else ("DURDU: " + ok if isinstance(ok, str) else "ZAMAN AŞIMI")
    return [f"{durum} ({gecen:.2f} sn)"] + _klip_icerik(t0, time.time(), 3, t0)


@sunucu.tool()
async def bekle(tur: str, deger: str = "", sure: float = 10) -> list:
    """Bir şey olana kadar ekranı izleyerek bekler (sayfa yüklendi, pencere açıldı, yazı göründü...).
    tur: pencere|pencere_degil|oge|oge_yok|yazi|degisim|sakin. Olunca hemen döner."""
    return await _isle(_bekle, tur, deger, sure)


def _bolge(x, y, genislik, yukseklik):
    s = goz.anlik()
    ham = s[2]
    o = goz.olcek
    x1, y1 = int(x / o), int(y / o)
    x2, y2 = int((x + genislik) / o), int((y + yukseklik) / o)
    parca = ham[max(0, y1):y2, max(0, x1):x2]
    satirlar = G.ocr(parca)
    metin = "\n".join(m for m, _ in satirlar) or "(yazı yok)"
    import cv2
    _, b = cv2.imencode(".png", parca)
    return [f"Bölgedeki yazı (OCR):\n{metin}", Image(data=b.tobytes(), format="png")]


@sunucu.tool()
async def bolge(x: int, y: int, genislik: int, yukseklik: int) -> list:
    """Ekranın bir bölgesini TAM çözünürlükte gönderir ve içindeki yazıyı okur (küçük yazılar için)."""
    return await _isle(_bolge, x, y, genislik, yukseklik)


if __name__ == "__main__":
    sunucu.run()
