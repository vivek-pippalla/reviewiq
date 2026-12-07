# Shared by the three root lifecycle commands.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$configFile = Join-Path $root ".env.$Project"
$composeArgs = @('compose', '--env-file', $configFile, '-f', (Join-Path $root 'compose.yaml'), '-p', $Project)
function Invoke-Stack {
    & docker @composeArgs @args
    if ($LASTEXITCODE -ne 0) { throw "Compose '$($args[0])' failed for $Project. Check Docker Desktop and the service diagnostics." }
}
function Test-StackConfig {
    if (!(Test-Path -LiteralPath $configFile)) { throw "Run setup.ps1 -Project $Project first." }
    foreach ($key in 'REVIEWIQ_JWT_SECRET','REVIEWIQ_POSTGRES_PASSWORD') {
        if ([Environment]::GetEnvironmentVariable($key)) { throw "Clear the shell override for $key so the persisted project secret is used." }
    }
    $cfg = (Invoke-Stack config --format json | Out-String | ConvertFrom-Json)
    if ($cfg.services.api.environment.REVIEWIQ_JWT_SECRET.Length -lt 32) { throw "Set a persistent JWT secret of at least 32 characters in $configFile." }
    return $cfg
}
function New-PrivateFileAcl {
    $acl = New-Object Security.AccessControl.FileSecurity
    $acl.SetAccessRuleProtection($true, $false)
    $owner = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $rule = [Security.AccessControl.FileSystemAccessRule]::new($owner, 'FullControl', 'Allow')
    $acl.AddAccessRule($rule)
    return $acl
}
function Initialize-StackConfig {
    $acl = New-PrivateFileAcl
    if (!(Test-Path -LiteralPath $configFile)) {
        $template = [IO.File]::ReadAllText((Join-Path $root '.env.phase1.example'))
        $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
        try {
            foreach ($key in 'REVIEWIQ_POSTGRES_PASSWORD','REVIEWIQ_JWT_SECRET') {
                $bytes = New-Object byte[] 32
                $rng.GetBytes($bytes)
                $template = $template -replace "(?m)^$key=\r?$", ("$key=" + [BitConverter]::ToString($bytes).Replace('-',''))
            }
            $stream = [IO.FileStream]::new($configFile, 'CreateNew', 'Write', 'None', 4096, 'None', $acl)
            try { $bytes = [Text.Encoding]::UTF8.GetBytes($template); $stream.Write($bytes,0,$bytes.Length) } finally { $stream.Dispose() }
        } finally { $rng.Dispose() }
    } else {
        [IO.File]::SetAccessControl($configFile, $acl)
    }
}
