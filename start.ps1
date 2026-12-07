param([ValidatePattern('^reviewiq-[a-z0-9-]+$')][string]$Project='reviewiq-local')
. "$PSScriptRoot/scripts/compose-runtime.ps1"
$cfg = Test-StackConfig
Invoke-Stack up -d --no-build --wait postgres redis
Invoke-Stack run --rm --no-deps -T api alembic upgrade head
Invoke-Stack up -d --no-build --wait --wait-timeout 180
Write-Host "ReviewIQ: http://127.0.0.1:$($cfg.services.frontend.ports[0].published)"
