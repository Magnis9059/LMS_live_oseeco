param(
    [string]$Message = "chore: update TikTok Live Host LMS"
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

python -m pytest -v
git add -A
$pending = git status --porcelain
if ($pending) {
    git commit -m $Message
}
if (git remote get-url origin 2>$null) {
    git push origin main
    Write-Host "Successfully pushed to https://github.com/Magnis9059/LMS_live_oseeco.git"
} else {
    Write-Host "Remote 'origin' belum diset. Jalankan: git remote add origin https://github.com/Magnis9059/LMS_live_oseeco.git && git push -u origin main"
}
