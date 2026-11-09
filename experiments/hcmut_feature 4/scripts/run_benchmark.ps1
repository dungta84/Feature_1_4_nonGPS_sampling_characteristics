# Export tau_s ablation benchmark results from completed M3 evaluation runs.
# Usage: .\run_benchmark.ps1 export [options]
param(
    [Parameter(Mandatory=$true)][string]$Command,
    [string]$Tau0Eval   = '',
    [string]$Tau0Bench  = '',
    [string]$Tau0M2db   = '',
    [string]$Tau10Eval  = '',
    [string]$Tau10Bench = '',
    [string]$Tau10Filter= '',
    [string]$Tau10M2db  = '',
    [string]$Tau20Eval  = '',
    [string]$Tau20Bench = '',
    [string]$Tau20Filter= '',
    [string]$Tau20M2db  = '',
    [string]$Tau40Eval  = '',
    [string]$Tau40Bench = '',
    [string]$Tau40Filter= '',
    [string]$Tau40M2db  = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot | Split-Path -Parent | Split-Path -Parent | Split-Path -Parent

$python = Join-Path $root '.venv312\Scripts\python.exe'
if (-not (Test-Path $python)) { throw "venv312 python not found: $python" }

if ($Command -eq 'export') {
    $args_list = @('export')
    if ($Tau0Eval)    { $args_list += '--tau0-eval',    $Tau0Eval }
    if ($Tau0Bench)   { $args_list += '--tau0-benchmark',$Tau0Bench }
    if ($Tau0M2db)    { $args_list += '--tau0-m2db',    $Tau0M2db }
    if ($Tau10Eval)   { $args_list += '--tau10-eval',   $Tau10Eval }
    if ($Tau10Bench)  { $args_list += '--tau10-benchmark',$Tau10Bench }
    if ($Tau10Filter) { $args_list += '--tau10-filter', $Tau10Filter }
    if ($Tau10M2db)   { $args_list += '--tau10-m2db',   $Tau10M2db }
    if ($Tau20Eval)   { $args_list += '--tau20-eval',   $Tau20Eval }
    if ($Tau20Bench)  { $args_list += '--tau20-benchmark',$Tau20Bench }
    if ($Tau20Filter) { $args_list += '--tau20-filter', $Tau20Filter }
    if ($Tau20M2db)   { $args_list += '--tau20-m2db',   $Tau20M2db }
    if ($Tau40Eval)   { $args_list += '--tau40-eval',   $Tau40Eval }
    if ($Tau40Bench)  { $args_list += '--tau40-benchmark',$Tau40Bench }
    if ($Tau40Filter) { $args_list += '--tau40-filter', $Tau40Filter }
    if ($Tau40M2db)   { $args_list += '--tau40-m2db',   $Tau40M2db }

    & $python -B -m 'experiments.hcmut_feature 4.scripts.milestone_benchmark' @args_list
} else {
    Write-Error "Unknown command: $Command. Use 'export'."
}
