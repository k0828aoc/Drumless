# Drumless first-time setup. Run by Drumless.bat when needed; safe to re-run.
#
# Installs everything inside this folder, so deleting the folder uninstalls it:
#   .tools\uv.exe      - uv, a standalone Python package manager
#   .tools\python\     - a private Python, if one is needed
#   .tools\uv-cache\   - download cache (same drive as .venv, so files are hard-linked, not copied)
#   .venv\             - the packages (PyTorch, Demucs, ...)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # makes Invoke-WebRequest much faster
$root = $PSScriptRoot
Set-Location $root

$tools = Join-Path $root ".tools"
$env:UV_CACHE_DIR = Join-Path $tools "uv-cache"
$env:UV_PYTHON_INSTALL_DIR = Join-Path $tools "python"
$env:UV_LINK_MODE = "hardlink"
$venvPy = Join-Path $root ".venv\Scripts\python.exe"

function Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Run($exe, [string[]]$argv) {
    & $exe @argv
    if ($LASTEXITCODE -ne 0) { throw "Command failed ($LASTEXITCODE): $exe $($argv -join ' ')" }
}

Write-Host "Setting up Drumless. The first time this downloads about 3 GB and can take several minutes." -ForegroundColor Yellow

# 1. uv
$uv = Join-Path $tools "uv.exe"
if (-not (Test-Path $uv)) {
    Step "Downloading uv (Python package manager)"
    New-Item -ItemType Directory -Force $tools | Out-Null
    $zip = Join-Path $tools "uv.zip"
    Invoke-WebRequest "https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip" -OutFile $zip
    # .NET's unzip rather than Expand-Archive, which breaks when Windows PowerShell
    # is started from PowerShell 7 (it picks up PS7's incompatible module).
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $unz = Join-Path $tools "uv-unzip"
    if (Test-Path $unz) { Remove-Item -Recurse -Force $unz }
    [System.IO.Compression.ZipFile]::ExtractToDirectory($zip, $unz)
    $found = Get-ChildItem $unz -Recurse -Filter "uv.exe" | Select-Object -First 1
    if (-not $found) { throw "uv.exe not found in the downloaded archive" }
    Move-Item $found.FullName $uv
    Remove-Item -Recurse -Force $unz, $zip
}

# 2. Python + virtual environment
if (-not (Test-Path $venvPy)) {
    Step "Creating the Python environment (downloads Python if needed)"
    Run $uv @("venv", ".venv", "--python", "3.12")
}

# 3. PyTorch: CUDA build if there is an NVIDIA GPU, otherwise the CPU build
$hasNvidia = $null -ne (Get-Command nvidia-smi -ErrorAction SilentlyContinue)
$torchIndex = @()
if ($hasNvidia) {
    Step "NVIDIA GPU found: installing PyTorch with CUDA (large download)"
    $torchIndex = @("--extra-index-url", "https://download.pytorch.org/whl/cu126")
} else {
    Step "No NVIDIA GPU found: installing the CPU version of PyTorch (slower processing)"
}
Run $uv (@("pip", "install", "--python", $venvPy, "torch", "torchaudio") + $torchIndex)

# 4. Everything else
Step "Installing the remaining packages"
Run $uv (@("pip", "install", "--python", $venvPy, "-r", "requirements.txt") + $torchIndex)

# 5. Download the separation model now rather than on first use
Step "Downloading the separation model (about 80 MB)"
Run $venvPy @("-c", "import drumless; drumless.load_model('htdemucs_ft'); print('Model ready.')")

# The download cache is only needed while installing. Installed files are hard links,
# so clearing it frees several GB without affecting .venv.
Step "Cleaning up the download cache"
Run $uv @("cache", "clean")

# Remember what was installed; Drumless.bat re-runs setup when requirements.txt changes.
Copy-Item requirements.txt (Join-Path $root ".venv\requirements.installed") -Force
Write-Host "`nSetup complete." -ForegroundColor Green
