param([Parameter(Mandatory=$true)][string]$Stage,[switch]$Follow)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
$runtime = Get-ChildItem -Path 'C:\Program Files\WindowsApps' -Filter 'OpenAI.CodexPrimaryRuntime*' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $runtime) { $runtime = Get-AppxPackage -Name '*CodexPrimaryRuntime*' | Select-Object -First 1 -ExpandProperty InstallLocation }
if ($env:STUDY_PYTHON) { $python = $env:STUDY_PYTHON }
elseif ($runtime) { $python = Join-Path $runtime 'dependencies\python\python.exe' }
else { throw 'Set STUDY_PYTHON to a Python 3.12 executable with the locked environment.' }
$env:HF_HUB_OFFLINE='1'
$env:PYTHONPATH='.cache/timestral-package;.cache/chronos-env/Lib/site-packages'
$env:PYTHONUTF8='1'
if ($Stage -eq 'test') { & $python -m unittest discover -s research/tests -v }
elseif ($Stage -eq 'reproduce') { & $python -m research.reproduce }
elseif ($Stage -eq 'refresh-pilot') { & $python -c 'from research.sampling import coverage,PILOT; coverage(PILOT)' }
elseif ($Follow) { & $python -m research.run $Stage --follow }
else { & $python -m research.run $Stage }
exit $LASTEXITCODE
