param(
    [string]$ApiBaseUrl = 'http://10.0.2.2:8000/api/',
    [string]$Device
)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $flutter = if (Test-Path .tools/flutter/bin/flutter.bat) {
        (Resolve-Path .tools/flutter/bin/flutter.bat).Path
    } else {
        (Get-Command flutter -ErrorAction Stop).Source
    }
    if (Test-Path .tools/android-sdk/platform-tools/adb.exe) {
        $env:ANDROID_HOME = (Resolve-Path .tools/android-sdk).Path
        $env:ANDROID_SDK_ROOT = $env:ANDROID_HOME
    }
    if (Test-Path .tools/gradle) {
        $env:GRADLE_USER_HOME = (Resolve-Path .tools/gradle).Path
    }
    if (Test-Path .tools/avd) {
        $env:ANDROID_USER_HOME = (Resolve-Path .tools/android-user).Path
        $env:ANDROID_AVD_HOME = (Resolve-Path .tools/avd).Path
    }
    $arguments = @('run', "--dart-define=API_BASE_URL=$ApiBaseUrl")
    if ($Device) { $arguments += @('-d', $Device) }
    Set-Location mobile
    & $flutter @arguments
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
