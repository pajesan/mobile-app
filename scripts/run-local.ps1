param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (Test-Path .tools/pgdata/PG_VERSION) {
        $postgres = (Resolve-Path .tools/pgsql/bin/pg_ctl.exe).Path
        & $postgres -D .tools/pgdata status | Out-Null
        if ($LASTEXITCODE -ne 0) {
            & $postgres -D .tools/pgdata -l .tools/pg.log -o '-h 127.0.0.1 -p 55438' -w start
            if ($LASTEXITCODE -ne 0) { throw 'Could not start the local PostgreSQL instance.' }
        }
    }
    & ./.venv/Scripts/python.exe backend/manage.py runserver "127.0.0.1:$Port" --noreload
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
