param([ValidatePattern('^reviewiq-[a-z0-9-]+$')][string]$Project='reviewiq-local', [switch]$Demo)
. "$PSScriptRoot/scripts/compose-runtime.ps1"
if (!(Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Install Docker Desktop with Linux containers and Compose v2.' }
if ((docker info --format '{{.OSType}}') -ne 'linux') { throw 'Start Docker Desktop in Linux container mode.' }
Initialize-StackConfig
$cfg = Test-StackConfig
foreach ($asset in 'best_model.keras','tokenizer.pkl') {
    if (!(Test-Path -LiteralPath (Join-Path $root $asset) -PathType Leaf)) {
        throw "Provision the approved $asset file in $root before starting Docker. See docs/development/LOCAL_STARTUP.md."
    }
}
foreach ($mount in $cfg.services.worker.volumes) {
    if ($mount.type -eq 'bind' -and !(Test-Path -LiteralPath $mount.source)) { throw "Missing $($mount.source). Provision the asset or configure its path in $configFile. See docs/development/LOCAL_STARTUP.md." }
}
$cache = ($cfg.services.worker.volumes | Where-Object target -eq '/models/huggingface').source
$spacy = ($cfg.services.worker.volumes | Where-Object target -eq '/models/spacy').source
if (!(Test-Path (Join-Path $spacy 'config.cfg'))) { throw 'Set REVIEWIQ_SPACY_PATH to the extracted en_core_web_sm model directory.' }
$snapshots = @('models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41','models--yangheng--deberta-v3-base-absa-v1.1/snapshots/*')
foreach ($snapshot in $snapshots) {
    if (!(Test-Path (Join-Path $cache "hub/$snapshot/config.json"))) { throw "Missing Hugging Face snapshot $snapshot. See docs/development/LOCAL_STARTUP.md." }
}
Invoke-Stack build
Invoke-Stack run --rm --no-deps -T api python -c "import json,os,urllib.request; tags=json.load(urllib.request.urlopen(os.environ['REVIEWIQ_OLLAMA_URL']+'/api/tags',timeout=10)); missing={'qwen3.5:2b','qwen2.5:3b'}-{m['name'] for m in tags['models']}; assert not missing, 'Provision explicitly using ollama pull: '+str(missing)"
if ($Demo) {
    & "$PSScriptRoot/start.ps1" -Project $Project
    Invoke-Stack exec api python -m app.seed --enable-demo
}
