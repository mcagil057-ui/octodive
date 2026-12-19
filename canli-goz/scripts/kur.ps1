# Canlı göz kurulumu: Python ortamını %LOCALAPPDATA%\canli-goz\venv içine kurar.
# Eklenti güncellenince bu klasör silinmez; yeniden kurmak gerekmez.
$ErrorActionPreference = "Continue"  # PS 5.1: native stderr "Stop" ile betiği durduruyor; çıkış kodları elle denetleniyor
$veri = if ($env:CANLI_GOZ_VERI) { $env:CANLI_GOZ_VERI } else { Join-Path $env:LOCALAPPDATA "canli-goz" }
$venv = Join-Path $veri "venv"
$vpy = Join-Path $venv "Scripts\python.exe"
New-Item -ItemType Directory -Force $veri | Out-Null

function Bul-Python {
    # 3.10+ gerekli (MCP kütüphanesi)
    $adaylar = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($s in "3.13", "3.12", "3.11", "3.10") {
            $p = (& py "-$s" -c "import sys;print(sys.executable)" 2>$null)
            if ($LASTEXITCODE -eq 0 -and $p) { $adaylar += $p.Trim() }
        }
    }
    $adaylar += Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python31*\python.exe" -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | ForEach-Object FullName
    foreach ($a in $adaylar) {
        $v = (& $a -c "import sys;print(sys.version_info[:2]>=(3,10) and sys.maxsize>2**32)" 2>$null)
        if ($v -eq "True") { return $a }
    }
    return $null
}

if (-not (Test-Path $vpy)) {
    $py = Bul-Python
    if (-not $py) {
        Write-Host "HATA: 64-bit Python 3.10 ya da daha yenisi bulunamadı."
        Write-Host "Kurmak için:  winget install --id Python.Python.3.12 -e --source winget --scope user"
        exit 1
    }
    Write-Host "Python bulundu: $py"
    Write-Host "Ortam kuruluyor: $venv"
    & $py -m venv $venv
}

& $vpy -m pip install -q --upgrade pip 2>$null
$paketler = "mss", "numpy", "opencv-python-headless", "uiautomation", "pywinauto", "pillow", "winsdk", "pystray", "faster-whisper", "sounddevice"
foreach ($p in $paketler) {
    & $vpy -m pip install -q --retries 5 $p
    if ($LASTEXITCODE -ne 0) { Write-Host "HATA: $p kurulamadı"; exit 1 }
}

# mcp: bazı ağlarda pip'in dizin isteği bozuluyor; olmazsa tekerlek dosyasını doğrudan indir.
& $vpy -c "import mcp.server.mcpserver" 2>$null
if ($LASTEXITCODE -ne 0) {
    & $vpy -m pip install -q --retries 5 "mcp>=2,<3" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "pip ile mcp kurulamadı; PyPI'den doğrudan indiriliyor..."
        $bilgi = Invoke-RestMethod "https://pypi.org/pypi/mcp/json"
        $whl = $bilgi.urls | Where-Object { $_.filename -like "*.whl" } | Select-Object -First 1
        $hedef = Join-Path $veri $whl.filename
        Invoke-WebRequest $whl.url -OutFile $hedef
        $ozet = (Get-FileHash $hedef -Algorithm SHA256).Hash.ToLower()
        if ($ozet -ne $whl.digests.sha256) { Write-Host "HATA: mcp dosyasının özeti tutmadı"; exit 1 }
        & $vpy -m pip install -q $hedef
        if ($LASTEXITCODE -ne 0) { Write-Host "HATA: mcp kurulamadı"; exit 1 }
    }
}

& $vpy -c "import mss, numpy, cv2, uiautomation, pywinauto, PIL, pystray, faster_whisper, sounddevice, mcp.server.mcpserver; import winsdk.windows.media.ocr; print('Tüm kütüphaneler tamam')"
if ($LASTEXITCODE -ne 0) { exit 1 }
# Sesli komut için konuşma tanıma modeli (Whisper small, ~470 MB) bir kez indirilir; sonra çevrimdışı.
Write-Host "Konuşma tanıma modeli hazırlanıyor (ilk kez ~470 MB indirilir)..."
& $vpy -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8'); print('Konuşma modeli tamam')"
if ($LASTEXITCODE -ne 0) { Write-Host "UYARI: konuşma modeli indirilemedi; sesli komut ilk kullanımda yeniden dener." }
Write-Host "Kurulum bitti. Claude Code'u yeniden başlat (ya da /reload-plugins), canli-goz araçları gelecek."
