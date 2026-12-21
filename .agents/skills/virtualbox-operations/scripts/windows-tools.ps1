param([Parameter(Mandatory=$true)][ValidateSet('ssh','git','VBoxManage')][string]$Tool)
$ErrorActionPreference = 'Stop'
$ShowProgress = -not ([Console]::IsOutputRedirected -or $env:NO_COLOR -or $env:VBOX_PLAIN -or
    $env:VBOX_NO_SPINNER -or $env:TERM -eq 'dumb')
try {
    if ($ShowProgress) { Write-Progress -Activity "Installing $Tool" -Status 'Waiting for Windows' -PercentComplete -1 }
    if ($Tool -eq 'ssh') {
        $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
        if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
            throw 'Open an approved administrator PowerShell session, relaunch start.ps1 and select OpenSSH Client again.'
        }
        $capability = Get-WindowsCapability -Online -Name 'OpenSSH.Client~~~~0.0.1.0'
        if ($capability.State -ne 'Installed') {
            $result = Add-WindowsCapability -Online -Name 'OpenSSH.Client~~~~0.0.1.0'
            if ($result.RestartNeeded) { Write-Host 'Windows reports a restart is needed. No restart was requested.' }
        }
    } else {
        $package = if ($Tool -eq 'git') { 'Git.Git' } else { 'Oracle.VirtualBox' }
        $winget = Get-Command winget.exe -CommandType Application -ErrorAction SilentlyContinue
        if (-not $winget) { throw 'WinGet is unavailable. See https://learn.microsoft.com/windows/package-manager/winget/' }
        & $winget.Path install --id $package --exact --source winget --silent
        if ($LASTEXITCODE -ne 0) { throw "WinGet returned $LASTEXITCODE. Check package availability and access." }
    }
} catch {
    Write-Warning $_.Exception.Message
    exit 1
} finally {
    if ($ShowProgress) { Write-Progress -Activity "Installing $Tool" -Completed }
}
