param([Parameter(ValueFromRemainingArguments=$true)][string[]]$TaskArguments)
$ErrorActionPreference = 'Stop'
$taskProject = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$taskRepository = Split-Path -Parent (Split-Path -Parent $taskProject)
Push-Location -LiteralPath $taskRepository
try {
    & (Join-Path $taskRepository '.venv312/Scripts/python.exe') -B -m 'experiments.hcmut_feature 4.scripts.reference_filter' @TaskArguments
    $taskExitCode = $LASTEXITCODE
} finally {
    Pop-Location
}
exit $taskExitCode
