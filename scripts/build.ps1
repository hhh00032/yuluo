# Build YuLuo into dist\YuLuo on the D: drive.
# Every cache, temporary file and build artifact is redirected inside this repo.
[CmdletBinding()]
param(
    [string]$Python = ""
)

# Windows PowerShell 5 turns native stderr into terminating errors when
# ErrorActionPreference is Stop; keep Continue and check $LASTEXITCODE.
$ErrorActionPreference = "Continue"
$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $Python) { $Python = Join-Path $repo ".venv\Scripts\python.exe" }
if (-not (Test-Path -LiteralPath $Python)) {
    throw "Python environment not found: $Python. Create .venv in this repo and install dependencies from pyproject.toml first."
}

# All caches / temporary directories stay under the repository on D:.
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONNOUSERSITE = "1"
$env:TEMP = Join-Path $repo ".tmp"
$env:TMP = Join-Path $repo ".tmp"
$env:TMPDIR = Join-Path $repo ".tmp"
$env:UV_CACHE_DIR = Join-Path $repo ".cache\uv"
$env:PIP_CACHE_DIR = Join-Path $repo ".cache\pip"
$env:PYINSTALLER_CONFIG_DIR = Join-Path $repo ".cache\pyinstaller"
$env:XDG_CACHE_HOME = Join-Path $repo ".cache\xdg"
$env:QML_DISK_CACHE_PATH = Join-Path $repo ".cache\qml"
$env:QT_QPA_PLATFORM = "offscreen"
foreach ($d in @($env:TEMP, $env:PYINSTALLER_CONFIG_DIR, $env:XDG_CACHE_HOME, $env:QML_DISK_CACHE_PATH)) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
}

Write-Host "[1/4] Rendering application icon..."
& $Python (Join-Path $repo "scripts\make_icon.py") 2>&1 | ForEach-Object { Write-Host $_ }
if ($LASTEXITCODE -ne 0) { throw "Icon generation failed" }

Write-Host "[2/4] Running PyInstaller (onedir)..."
$distDir = Join-Path $repo "dist"
$workDir = Join-Path $repo "build\pyinstaller"
$spec = Join-Path $repo "packaging\YuLuo.spec"
New-Item -ItemType Directory -Force -Path $workDir | Out-Null
$pyiLog = Join-Path $workDir "pyinstaller.log"
& $Python -m PyInstaller --noconfirm --clean --log-level WARN --distpath $distDir --workpath $workDir $spec 2>&1 |
    ForEach-Object { "$_" } | Tee-Object -FilePath $pyiLog | ForEach-Object { Write-Host $_ }
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

$appDir = Join-Path $distDir "YuLuo"
$exe = Join-Path $appDir "YuLuo.exe"
if (-not (Test-Path -LiteralPath $exe)) { throw "Build output missing: $exe" }

Write-Host "[3/4] Copying SenseVoice-Small model and license files..."
$srcModel = Join-Path $repo "models\SenseVoice-Small"
$dstModel = Join-Path $appDir "models\SenseVoice-Small"
New-Item -ItemType Directory -Force -Path $dstModel | Out-Null
foreach ($name in @("SenseVoice-Encoder.fp16.onnx", "SenseVoice-CTC.fp16.onnx", "tokenizer.bpe.model")) {
    $from = Join-Path $srcModel $name
    if (-not (Test-Path -LiteralPath $from)) { throw "Missing model file: $from" }
    $to = Join-Path $dstModel $name
    if (-not (Test-Path -LiteralPath $to) -or ((Get-Item -LiteralPath $to).Length -ne (Get-Item -LiteralPath $from).Length)) {
        Copy-Item -LiteralPath $from -Destination $to -Force
    }
}
foreach ($name in @("LICENSE", "THIRD_PARTY_NOTICES.md", "README.md", "README.en.md")) {
    $from = Join-Path $repo $name
    if (Test-Path -LiteralPath $from) { Copy-Item -LiteralPath $from -Destination (Join-Path $appDir $name) -Force }
}
$srcLicenses = Join-Path $repo "licenses"
if (-not (Test-Path -LiteralPath $srcLicenses)) { throw "Missing license archive: $srcLicenses" }
Copy-Item -LiteralPath $srcLicenses -Destination (Join-Path $appDir "licenses") -Recurse -Force
foreach ($name in @("README.md", "README.en.md")) {
    Copy-Item -LiteralPath (Join-Path $repo "models\$name") -Destination (Join-Path $appDir "models\$name") -Force
}

Write-Host "[4/4] Done."
$sizeMB = [math]::Round(((Get-ChildItem -LiteralPath $appDir -Recurse -File | Measure-Object Length -Sum).Sum / 1MB), 1)
Write-Host "Output folder: $appDir"
Write-Host "Executable:    $exe"
Write-Host "Bundle size:   about $sizeMB MB"
