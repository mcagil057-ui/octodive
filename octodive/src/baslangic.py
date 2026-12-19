"""Windows açılışında Octodive: Başlangıç klasörüne kısayol koyar ya da kaldırır.

Kısayol: %APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\Startup\\Octodive.lnk
Kullanıcı bunu ayarlar sayfasından, Windows'un Görev Yöneticisi → Başlangıç uygulamaları sekmesinden
ya da kısayolu silerek kapatabilir.
"""
import os

KOK = os.path.dirname(os.path.abspath(__file__))
VERI = os.environ.get("OCTODIVE_VERI") or os.path.join(os.environ.get("LOCALAPPDATA", "."), "octodive")
KLASOR = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
KISAYOL = os.path.join(KLASOR, "Octodive.lnk")
PYTHONW = os.path.join(VERI, "venv", "Scripts", "pythonw.exe")
BETIK = os.path.join(KOK, "baslat.pyw")
SIMGE_PNG = os.path.join(KOK, "..", ".claude-plugin", "icon.png")
SIMGE_ICO = os.path.join(VERI, "octodive.ico")


def var_mi():
    return os.path.exists(KISAYOL)


def _simge():
    try:
        from PIL import Image
        if not os.path.exists(SIMGE_ICO):
            Image.open(SIMGE_PNG).convert("RGBA").save(SIMGE_ICO, sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
        return SIMGE_ICO
    except Exception:
        return None


def ekle():
    import comtypes
    import comtypes.client as cc
    comtypes.CoInitialize()
    os.makedirs(KLASOR, exist_ok=True)
    k = cc.CreateObject("WScript.Shell", dynamic=True).CreateShortcut(KISAYOL)  # dynamic: Save() görünsün
    k.TargetPath = PYTHONW
    k.Arguments = f'"{BETIK}"'
    k.WorkingDirectory = KOK
    k.Description = "Octodive: Claude'un ekranı gördüğü sesli hızlı mod"
    ico = _simge()
    if ico:
        k.IconLocation = ico
    k.Save()
    return var_mi()


def kaldir():
    try:
        os.remove(KISAYOL)
    except FileNotFoundError:
        pass
    return var_mi()


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "ekle":
        print("eklendi" if ekle() else "eklenemedi", KISAYOL)
    elif len(sys.argv) > 1 and sys.argv[1] == "kaldir":
        print("kaldırıldı" if not kaldir() else "kaldırılamadı")
    else:
        print("açılışta başlıyor" if var_mi() else "açılışta başlamıyor", KISAYOL)
