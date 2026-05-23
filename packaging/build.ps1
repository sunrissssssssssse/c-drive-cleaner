$ErrorActionPreference = "Stop"

Set-Location (Split-Path -Parent $PSScriptRoot)

python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm --clean --noconsole --name "CDriveCleaner" --paths src src\c_drive_cleaner\__main__.py

if (Test-Path CDriveCleaner-portable.zip) {
    Remove-Item CDriveCleaner-portable.zip -Force
}
Compress-Archive -Path dist\CDriveCleaner -DestinationPath CDriveCleaner-portable.zip -Force

Write-Host "Build finished: dist\CDriveCleaner"
Write-Host "Portable package: CDriveCleaner-portable.zip"
