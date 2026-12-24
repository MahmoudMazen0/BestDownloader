# BestDownloader - one-command Windows build (PyInstaller).
# Usage:
#   powershell -ExecutionPolicy Bypass -File build.ps1            # -> dist\BestDownloader.exe
#   powershell -ExecutionPolicy Bypass -File build.ps1 -Version 2.6.0  # -> dist\BestDownloader-v2.6.0.exe
param(
  [string]$Version = ""
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $MyInvocation.MyCommand.Path)

$PyInstallerExe = $null
$PyInstallerArgs = @()
if (Get-Command pyinstaller -ErrorAction SilentlyContinue) {
  $PyInstallerExe = "pyinstaller"
} else {
  python -c "import PyInstaller" 2>$null | Out-Null
  if ($LASTEXITCODE -eq 0) {
    $PyInstallerExe = "python"
    $PyInstallerArgs = @("-m", "PyInstaller")
  }
}
if (-not $PyInstallerExe) {
  Write-Error "PyInstaller not found. Install with: pip install pyinstaller"
  exit 1
}

# Gate: bundled ffmpeg must really contain libx265, otherwise HEVC silently fails.
python -c "import imageio_ffmpeg, subprocess, sys; exe = imageio_ffmpeg.get_ffmpeg_exe(); r = subprocess.run([exe, '-hide_banner', '-h', 'encoder=libx265'], capture_output=True, text=True); ok = r.returncode == 0 and 'libx265' in (r.stdout + r.stderr).lower(); print('libx265 gate:', 'OK' if ok else 'MISSING'); sys.exit(0 if ok else 1)"
if ($LASTEXITCODE -ne 0) {
  Write-Error "Bundled ffmpeg lacks libx265 (encoder=libx265 probe failed). Refusing to build a broken HEVC package."
  exit 1
}

Write-Host "Building BestDownloader..." -ForegroundColor Cyan
& $PyInstallerExe @PyInstallerArgs --clean --noconfirm BestDownloader.spec

$src = Join-Path "dist" "BestDownloader.exe"
if (-not (Test-Path $src)) {
  Write-Error "Build failed: $src not produced."
  exit 1
}

if ($Version -ne "") {
  $dst = Join-Path "dist" ("BestDownloader-v{0}.exe" -f $Version)
  Copy-Item $src $dst -Force
  Write-Host ("Done: {0} ({1:N1} MB)" -f $dst, ((Get-Item $dst).Length / 1MB)) -ForegroundColor Green
} else {
  Write-Host ("Done: {0} ({1:N1} MB)" -f $src, ((Get-Item $src).Length / 1MB)) -ForegroundColor Green
}
