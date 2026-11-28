param([string]$Origin = 'http://127.0.0.1:8000')
$ErrorActionPreference = 'Stop'
$api = "$Origin/api"
$credential = Read-Host 'Password for demo_student' -AsSecureString
$password = [Net.NetworkCredential]::new('', $credential).Password
$body = @{username='demo_student'; password=$password} | ConvertTo-Json
$login = Invoke-RestMethod "$api/auth/login/" -Method Post -ContentType 'application/json' -Body $body
$headers = @{Authorization="Token $($login.token)"}
try {
    $profile = Invoke-RestMethod "$api/profile/" -Headers $headers
    $requests = Invoke-RestMethod "$api/requests/" -Headers $headers
    $schema = Invoke-WebRequest "$api/schema/" -UseBasicParsing
    if ($profile.role -ne 'requester' -or $null -eq $requests.count -or $schema.StatusCode -ne 200) {
        throw 'Unexpected API response.'
    }
    Write-Output "Live HTTP checks passed for profile, requests, and OpenAPI."
} finally {
    Invoke-RestMethod "$api/auth/logout/" -Method Post -Headers $headers | Out-Null
}
