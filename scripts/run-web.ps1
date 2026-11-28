param([int]$Port = 5173)

$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $flutter = if (Test-Path .tools/flutter/bin/flutter.bat) {
        (Resolve-Path .tools/flutter/bin/flutter.bat).Path
    } else {
        (Get-Command flutter -ErrorAction Stop).Source
    }
    Set-Location mobile
    & $flutter run -d chrome --web-port $Port `
        --dart-define=API_BASE_URL=http://127.0.0.1:8000/api/
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
