param(
    [string]$RunId = 'full_867dd819c5',
    [string]$TestRunId = 'tests_03ea8c183f'
)
$ErrorActionPreference = 'Stop'
$taskProject = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$taskRepository = Split-Path -Parent (Split-Path -Parent $taskProject)
$taskScratch = Join-Path $taskProject ('outputs/milestone_1/tmp/audit_' + [guid]::NewGuid().ToString('N').Substring(0,10))
New-Item -ItemType Directory -Path $taskScratch -Force | Out-Null
$taskEnvironment = @{
    TEMP=$taskScratch; TMP=$taskScratch; TMPDIR=$taskScratch;
    PYTHONDONTWRITEBYTECODE='1'; PYTHONPYCACHEPREFIX=(Join-Path $taskScratch 'bytecode');
    MPLCONFIGDIR=(Join-Path $taskScratch 'matplotlib'); XDG_CACHE_HOME=(Join-Path $taskScratch 'xdg');
    NUMBA_CACHE_DIR=(Join-Path $taskScratch 'numba'); JOBLIB_TEMP_FOLDER=$taskScratch;
    CPL_TMPDIR=$taskScratch; GDAL_PAM_ENABLED='NO'; PROJ_NETWORK='OFF'
}
$taskPrevious = @{}
foreach($taskKey in $taskEnvironment.Keys){
    $taskPrevious[$taskKey]=[Environment]::GetEnvironmentVariable($taskKey,'Process')
    [Environment]::SetEnvironmentVariable($taskKey,$taskEnvironment[$taskKey],'Process')
}
Push-Location -LiteralPath $taskRepository
try {
    & (Join-Path $taskRepository '.venv312/Scripts/python.exe') -B -m 'experiments.hcmut_feature 4.src.completion' --run-id $RunId --test-run-id $TestRunId
    $taskExitCode=$LASTEXITCODE
} finally {
    Pop-Location
    foreach($taskKey in $taskEnvironment.Keys){[Environment]::SetEnvironmentVariable($taskKey,$taskPrevious[$taskKey],'Process')}
}
exit $taskExitCode
