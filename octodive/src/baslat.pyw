"""Octodive'ı pencere açmadan başlatır (Windows açılışında Başlangıç kısayolu bunu çalıştırır).

pythonw.exe ile çalışır: konsol penceresi yoktur. Çıktı %LOCALAPPDATA%\\octodive\\baslangic_gunlugu.txt dosyasına yazılır.
Octodive zaten açıksa (hızlı mod çalışıyorsa) ikinci kez açmaz.
"""
import ctypes
import os
import sys
import time
import urllib.request

KOK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, KOK)
os.chdir(KOK)
os.environ.setdefault("HF_HUB_OFFLINE", "1")  # konuşma modeli zaten indirildi: açılışta internete sorma

VERI = os.environ.get("OCTODIVE_VERI") or os.path.join(os.environ["LOCALAPPDATA"], "octodive")
os.makedirs(VERI, exist_ok=True)
GUNLUK = os.path.join(VERI, "baslangic_gunlugu.txt")


def _acik_mi():
    port = os.environ.get("OCTODIVE_PORT", "8765")
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/durum", timeout=2):
            return True
    except Exception:
        return False


def main():
    # Aynı anda iki başlatıcı çalışmasın (Windows mutex'i süreç kapanınca kendiliğinden kalkar)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    global _mutex
    _mutex = k32.CreateMutexW(None, False, "Local\\OctodiveKalici")
    if ctypes.get_last_error() == 183 or _acik_mi():  # ERROR_ALREADY_EXISTS
        return
    f = open(GUNLUK, "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = f
    print(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} Octodive başlıyor", flush=True)
    import kalici
    kalici.sunucu_baslat()


_mutex = None
if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        with open(GUNLUK, "a", encoding="utf-8") as g:
            traceback.print_exc(file=g)
