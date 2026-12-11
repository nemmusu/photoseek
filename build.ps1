# Builds PhotoSeek for Windows:
#   1. a standalone application (PyInstaller)      -> build\dist\PhotoSeek\PhotoSeek.exe
#   2. the installer (Inno Setup)                  -> dist\PhotoSeek-Setup-<version>.exe
# Needs only Python 3.9+ on the build machine. Inno Setup is fetched into tools\ if it is not installed.
#
#   powershell -ExecutionPolicy Bypass -File build.ps1 [-SkipInstaller]
param([switch]$SkipInstaller)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

function Step($t) { Write-Host ""; Write-Host "== $t" -ForegroundColor Cyan }
function Check($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" } }

# ---------------------------------------------------------------- build environment
Step "Build environment"
$Venv = Join-Path $Root '.venv-build'
$Py = Join-Path $Venv 'Scripts\python.exe'
if (-not (Test-Path $Py)) {
    $base = $null
    foreach ($c in @(Get-Command python -All -ErrorAction SilentlyContinue)) {
        if ($c.Source -notlike '*WindowsApps*') { $base = $c.Source; break }
    }
    if (-not $base -and (Get-Command py -ErrorAction SilentlyContinue)) { $base = (& py -3 -c "import sys; print(sys.executable)") }
    if (-not $base) { throw "Python 3.9+ was not found. Install it from https://www.python.org/downloads/" }
    & $base -m venv $Venv; Check "venv"
}
& $Py -m pip install --disable-pip-version-check --quiet --upgrade pip
& $Py -m pip install --disable-pip-version-check --quiet -r requirements.txt pyinstaller; Check "pip install"
$Version = (& $Py -c "import engine; print(engine.__version__)").Trim()
Write-Host "PhotoSeek $Version"

# ---------------------------------------------------------------- application
Step "Application (PyInstaller)"
New-Item -ItemType Directory -Force build | Out-Null
$v = ($Version.Split('.') + @('0', '0', '0', '0'))[0..3] -join ', '
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($v), prodvers=($v), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'PhotoSeek'),
      StringStruct('FileDescription', 'PhotoSeek'),
      StringStruct('FileVersion', '$Version'),
      StringStruct('InternalName', 'PhotoSeek'),
      StringStruct('OriginalFilename', 'PhotoSeek.exe'),
      StringStruct('ProductName', 'PhotoSeek'),
      StringStruct('ProductVersion', '$Version')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"@ | Out-File build\version_info.txt -Encoding utf8

& $Py -m PyInstaller --noconfirm --clean --log-level WARN --windowed --name PhotoSeek `
    --icon (Join-Path $Root 'assets\icon.ico') `
    --version-file (Join-Path $Root 'build\version_info.txt') `
    --add-data ((Join-Path $Root 'assets\icon.ico') + ';assets') `
    --collect-all pillow_heif `
    --exclude-module tkinter --exclude-module unittest --exclude-module pydoc `
    --distpath build\dist --workpath build\work --specpath build `
    photoseek.py
Check "PyInstaller"
$Exe = Join-Path $Root 'build\dist\PhotoSeek\PhotoSeek.exe'
if (-not (Test-Path $Exe)) { throw "PhotoSeek.exe was not produced" }
$mb = [math]::Round(((Get-ChildItem build\dist\PhotoSeek -Recurse | Measure-Object Length -Sum).Sum) / 1MB)
Write-Host "Application folder: $mb MB"
if ($SkipInstaller) { return }

# ---------------------------------------------------------------- installer
Step "Installer (Inno Setup)"
$Iscc = @(
    (Join-Path $Root 'tools\InnoSetup\ISCC.exe'),
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 7\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    Write-Host "Inno Setup not found: fetching the official release into tools\InnoSetup..."
    $rel = Invoke-RestMethod 'https://api.github.com/repos/jrsoftware/issrc/releases/latest' -Headers @{ 'User-Agent' = 'photoseek-build' }
    $asset = $rel.assets | Where-Object { $_.name -match '^innosetup-[\d.]+(-x64)?\.exe$' } | Select-Object -First 1
    if (-not $asset) { throw "Inno Setup download not found" }
    $setup = Join-Path $Root "build\$($asset.name)"
    Invoke-WebRequest $asset.browser_download_url -OutFile $setup
    $sig = Get-AuthenticodeSignature $setup
    if ($sig.Status -ne 'Valid') { throw "Inno Setup download has no valid signature ($($sig.Status))" }
    Write-Host "Signed by: $($sig.SignerCertificate.Subject)"
    $dir = Join-Path $Root 'tools\InnoSetup'
    Start-Process $setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/CURRENTUSER', '/NOICONS', '/NORESTART', "/DIR=`"$dir`"" -Wait
    $Iscc = Join-Path $dir 'ISCC.exe'
    if (-not (Test-Path $Iscc)) { throw "Inno Setup could not be installed in $dir" }
}
& $Iscc /Qp "/DAppVersion=$Version" installer\photoseek.iss; Check "Inno Setup"
$Out = Join-Path $Root "dist\PhotoSeek-Setup-$Version.exe"
Write-Host ""
Write-Host "Done: $Out ($([math]::Round((Get-Item $Out).Length / 1MB)) MB)" -ForegroundColor Green
