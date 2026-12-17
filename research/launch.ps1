param([Parameter(Mandatory=$true)][string]$Stage,[switch]$Follow)
$ErrorActionPreference = 'Stop'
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
elseif ($Stage -eq 'reproduce') { & $python -m research.reproduce }
elseif ($Stage -eq 'refresh-pilot') { & $python -c 'from research.sampling import coverage,PILOT; coverage(PILOT)' }
elseif ($Follow) { & $python -m research.run $Stage --follow }
else { & $python -m research.run $Stage }
exit $LASTEXITCODE
