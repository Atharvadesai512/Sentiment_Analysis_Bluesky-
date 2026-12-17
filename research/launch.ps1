param([Parameter(Mandatory=$true)][string]$Stage,[switch]$Follow,[string]$Bundle)
$ErrorActionPreference = 'Stop'
if ($Bundle) { $Bundle = (Resolve-Path -LiteralPath $Bundle).Path }
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$runtime = Get-ChildItem -Path (Join-Path $env:ProgramFiles 'WindowsApps') -Filter 'OpenAI.CodexPrimaryRuntime*' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
if (-not $runtime) { $runtime = Get-AppxPackage -Name '*CodexPrimaryRuntime*' | Select-Object -First 1 -ExpandProperty InstallLocation }
if ($env:STUDY_PYTHON) { $python = $env:STUDY_PYTHON }
elseif ($runtime) { $python = Join-Path $runtime 'dependencies\python\python.exe' }
else { throw 'Set STUDY_PYTHON to a Python 3.12 executable with the locked environment.' }
$env:HF_HUB_OFFLINE='1'
$env:TOKENIZERS_PARALLELISM='false'
$env:CUBLAS_WORKSPACE_CONFIG=':4096:8'
$env:PYTHONPATH='.cache/timestral-package;.cache/chronos-env/Lib/site-packages'
if ($Stage -ne 'reproduce') { $env:PYTHONPATH='.cache/gpu-torch;' + $env:PYTHONPATH }
$env:PYTHONUTF8='1'
if ($Stage -eq 'test') { & $python -m unittest discover -s research/tests -v }
elseif ($Stage -eq 'restore') {
    if (-not $Bundle) { throw 'Use restore -Bundle with the final encrypted GitHub artifact zip.' }
    & $python -m research.cloud.restore $Bundle
}
elseif ($Follow) { & $python -m research.run $Stage --follow }
else { & $python -m research.run $Stage }
exit $LASTEXITCODE
