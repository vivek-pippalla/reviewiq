param(
    [Parameter(Mandatory)][ValidatePattern('^reviewiq-[a-z0-9-]+$')][string]$Project,
    [Parameter(Mandatory)][string]$Backup,
    [Parameter(Mandatory)][string]$ConfirmProject
)
. "$PSScriptRoot/scripts/compose-runtime.ps1"
if ($ConfirmProject -cne $Project) { throw 'Repeat the destination project name in -ConfirmProject.' }
$archive = (Get-Item -LiteralPath $Backup).FullName
if (!(Test-Path -LiteralPath (Join-Path $archive 'SHA256SUMS') -PathType Leaf)) { throw 'Incomplete backup.' }
if (!(Test-Path -LiteralPath $configFile)) { Initialize-StackConfig }
$cfg = Test-StackConfig
$existing = @(docker volume ls --format '{{.Name}}')
if ($LASTEXITCODE) { throw 'Cannot inspect destination volumes.' }
foreach ($volume in $cfg.volumes.PSObject.Properties.Value) {
    if ($volume.name -in $existing) { throw 'Destination volume already exists. Choose a fresh project.' }
}
$helper = Join-Path $root 'scripts/recovery.sh'
Invoke-Stack up -d --wait postgres
$uploadVolume = $cfg.volumes.upload_data.name
docker volume create --label "com.docker.compose.project=$Project" --label 'com.docker.compose.volume=upload_data' $uploadVolume | Out-Null
if ($LASTEXITCODE) { throw 'Could not initialize the destination upload volume.' }
Invoke-Stack run --rm --no-deps -T -v "${archive}:/backup:ro" -v "${helper}:/recovery.sh:ro" -v "$($cfg.volumes.upload_data.name):/uploads" postgres bash /recovery.sh restore
Write-Host "Restored $Project. Verify the database and uploads before starting the application."
