# One-click build script for MadokaBlackCat.exe (v2.0 Cel-Shaded Edition)
$ErrorActionPreference = "Stop"

$py = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    throw "Virtual environment not found. Run: python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt"
}

Write-Host "1/2 Building standalone Windows .exe with PyInstaller..."
& $py -m PyInstaller `
    --noconfirm `
    --clean `
    --noconsole `
    --onefile `
    --name "MadokaBlackCat" `
    --icon "assets\icon.ico" `
    --add-data "assets;assets" `
    --exclude-module PIL `
    --exclude-module tkinter `
    --exclude-module PySide6.QtWebEngineCore `
    --exclude-module PySide6.QtWebEngineWidgets `
    --exclude-module PySide6.QtWebChannel `
    --exclude-module PySide6.QtQml `
    --exclude-module PySide6.QtQuick `
    --exclude-module PySide6.QtQuickWidgets `
    --exclude-module PySide6.Qt3DCore `
    --exclude-module PySide6.QtMultimedia `
    --exclude-module PySide6.QtNetwork `
    --exclude-module PySide6.QtSql `
    --exclude-module PySide6.QtPdf `
    --exclude-module PySide6.QtCharts `
    main.py

Write-Host "2/2 Packaging friend-ready release\MadokaBlackCat.zip..."
Compress-Archive -Path "dist\MadokaBlackCat.exe", "release\使用说明.txt" -DestinationPath "release\MadokaBlackCat.zip" -Force

$exe = Get-Item "dist\MadokaBlackCat.exe"
$zip = Get-Item "release\MadokaBlackCat.zip"
Write-Host "Build succeeded:"
Write-Host "  EXE: $($exe.FullName) ($([math]::Round($exe.Length / 1MB, 2)) MB)"
Write-Host "  ZIP: $($zip.FullName) ($([math]::Round($zip.Length / 1MB, 2)) MB)"
