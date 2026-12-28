Set-Location $PSScriptRoot
Write-Host "Starting IMMORTAL local dashboard..."
if (Get-Command py -ErrorAction SilentlyContinue) {
  py -3 server.py
} else {
  python server.py
}
