# Ultra-fast 1-second build script for standalone ~0.5 MB C# WPF (.NET Framework 4.8) test build
$ErrorActionPreference = "Stop"

$fw = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319"
$csc = Join-Path $fw "csc.exe"
$wpf = Join-Path $fw "WPF"

if (-not (Test-Path $csc)) {
    throw ".NET Framework 4.8 csc.exe not found at $csc"
}

$outDir = "test_build"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$outExe = Join-Path $outDir "MadokaBlackCat_Test.exe"

$argsList = @(
    "/nologo",
    "/target:winexe",
    "/optimize+",
    "/platform:anycpu",
    "/win32icon:assets\icon.ico",
    "/out:$outExe",
    "/r:$wpf\PresentationCore.dll",
    "/r:$wpf\PresentationFramework.dll",
    "/r:$wpf\WindowsBase.dll",
    "/r:System.Xaml.dll",
    "/r:System.Drawing.dll",
    "/r:System.Windows.Forms.dll",
    "/resource:assets\icon.ico,icon.ico",
    "/resource:assets\icon.png,icon.png"
)

foreach ($variant in @("cat", "cat_ribbon", "bigcat", "bigcat_ribbon", "tiger", "tiger_ribbon", "buffalo", "buffalo_ribbon")) {
    foreach ($anim in @("idle", "walk", "chase", "sleep", "drag", "happy", "eat", "groom", "perch", "stretch")) {
        if ($variant -ne "cat" -and $variant -ne "cat_ribbon" -and ($anim -eq "chase" -or $anim -eq "stretch")) {
            continue
        }
        $file = "assets\$variant\$anim.png"
        if (-not (Test-Path $file)) { throw "Missing sprite asset: $file" }
        $argsList += "/resource:$file,${variant}_${anim}.png"
    }
}

$sources = Get-ChildItem "wpf_app\*.cs" | ForEach-Object { $_.FullName }
$argsList += $sources

Write-Host "Compiling standalone C# WPF (.NET Framework 4.8) test build..."
& $csc @argsList
if ($LASTEXITCODE -ne 0) {
    throw "csc.exe failed with exit code $LASTEXITCODE"
}

$exe = Get-Item $outExe
$kb = [math]::Round($exe.Length / 1KB, 1)
$mb = [math]::Round($exe.Length / 1MB, 2)
Write-Host "SUCCESS! Built: $($exe.FullName)"
Write-Host "File size: $kb KB ($mb MB) -- zero external dependencies, runs natively on Win10/Win11!"
