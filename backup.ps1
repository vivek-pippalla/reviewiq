param(
    [Parameter(Mandatory)][ValidatePattern('^reviewiq-[a-z0-9-]+$')][string]$Project,
    [Parameter(Mandatory)][string]$Destination
)
. "$PSScriptRoot/scripts/compose-runtime.ps1"
$cfg = Test-StackConfig
$running = @(Invoke-Stack ps --services --status running)
if ('postgres' -notin $running -or @($running | Where-Object { $_ -notin 'postgres','redis' }).Count) {
    throw 'Drain jobs and stop frontend, api and worker. Leave postgres running.'
}
if (Test-Path -LiteralPath $Destination) { throw 'Choose a new backup directory.' }
$archive = (New-Item -ItemType Directory -Path $Destination).FullName
$acl = New-Object Security.AccessControl.DirectorySecurity
$acl.SetAccessRuleProtection($true, $false)
$owner = [Security.Principal.WindowsIdentity]::GetCurrent().User
$acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new(
    $owner, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow'
))
[IO.Directory]::SetAccessControl($archive, $acl)
$helper = Join-Path $root 'scripts/recovery.sh'
Invoke-Stack run --rm --no-deps -T -v "${archive}:/backup" -v "${helper}:/recovery.sh:ro" -v "$($cfg.volumes.upload_data.name):/uploads:ro" postgres bash /recovery.sh backup
Write-Host "Completed backup at $archive"
