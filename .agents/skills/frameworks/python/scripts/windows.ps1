# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
param([switch]$LocalSetup)
$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$admin = ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
try { $machine = [Environment]::MachineName } catch { $machine = $null }
if (!$machine) {
    if (!$LocalSetup) { exit 1 }
    $machine = 'LOCAL'
}
Write-Host "[1/3] $machine | Windows $([Environment]::OSVersion.Version) | $($identity.Name) | Administrator $admin"
if (!$LocalSetup -and (Read-Host 'Confirm hostname or Enter to cancel') -ne $machine) { exit 1 }
function Test-Runtime {
    $paths = @(Get-Command py.exe,python.exe,python3.exe -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty Source)
    $paths += @(Get-Item "$env:ProgramFiles\Python3*\python.exe","$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty FullName)
    foreach ($exe in $paths) {
        if ($exe -like '*\WindowsApps\python*.exe') { continue }
        $prefix = @()
        if ($exe -like '*\py.exe') { $prefix = @('-3') }
        & $exe @prefix -I -B -c 'import sys,ssl;sys.exit(sys.version_info < (3,11))' 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Host "READY | $exe"
            Write-Host (& $exe @prefix --version)
            return $true
        }
    }
    return $false
}
Write-Host '[2/3] Checking Python 3.11+ with TLS'
try {
    if (Test-Runtime) { exit 0 }
} catch { Write-Host 'Check interpreter access.'; exit 1 }

Write-Host '[1] Install for current user  [2] All users  [3] Change account  [0] Cancel'
switch (Read-Host 'Scope') {
    '1' { $scope = 'user' }
    '2' {
        if (!$admin) { Write-Host 'Administrator session required.'; exit 42 }
        $scope = 'machine'
    }
    '3' { exit 42 }
    default { exit 1 }
}
if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) {
    Write-Host 'WinGet unavailable. Use the signed python.org installer.'
    exit 1
}
Write-Host "[3/3] $machine | winget install --id Python.Python.3.13 --exact --source winget --scope $scope"
Write-Host 'Uses disk and network. May change PATH and associations. Confirm backup and approval.'
Write-Host 'Uninstall may leave settings behind.'
if ((Read-Host "Type INSTALL $machine") -cne "INSTALL $machine") { exit 1 }
winget.exe install --id Python.Python.3.13 --exact --source winget --scope $scope
if ($LASTEXITCODE -ne 0) { exit 1 }
if (!(Test-Runtime)) { Write-Host 'Unverified. Recheck in a new login.'; exit 1 }
exit 0
