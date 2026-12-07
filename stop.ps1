param([ValidatePattern('^reviewiq-[a-z0-9-]+$')][string]$Project='reviewiq-local')
. "$PSScriptRoot/scripts/compose-runtime.ps1"
Invoke-Stack stop
