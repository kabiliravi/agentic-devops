# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
$ErrorActionPreference = 'Stop'
if (Get-Command python.exe -ErrorAction SilentlyContinue) {
    python.exe -c 'import sys; sys.exit(sys.version_info < (3, 10))'
    if ($LASTEXITCODE -eq 0) {
        python.exe -B "$PSScriptRoot/scripts/cli.py"
        return
    }
}
function Start-RemoteSetup {
    if (!(Get-Command ssh.exe -ErrorAction SilentlyContinue)) {
        Write-Host 'Install the OpenSSH client first.'
        return
    }
    $target = Read-Host 'Trusted SSH alias, DNS name or IP (blank goes back)'
    if ($target -notmatch '^[A-Za-z0-9_:][A-Za-z0-9_.:-]*$') { Write-Host 'Invalid host.'; return }
    $port = Read-Host 'SSH port [22]'
    if (!$port) { $port = '22' }
    if ($port -notmatch '^[0-9]{1,5}$' -or [int]$port -notin 1..65535) { Write-Host 'Invalid port.'; return }
    $options = @('-o','StrictHostKeyChecking=yes','-o','ForwardAgent=no',
        '-o','ClearAllForwardings=yes','-o','ConnectTimeout=12','-p',$port)
    $identity = Read-Host 'Local SSH login key file (Enter for normal SSH)'
    if ($identity) {
        if ($identity -match '\.pub$' -or !(Test-Path -LiteralPath $identity -PathType Leaf)) {
            Write-Host 'Expected an existing private login key file.'
            return
        }
        $options += @('-i', $identity, '-o', 'IdentitiesOnly=yes')
    }
    do {
        $account = Read-Host 'SSH username (blank goes back)'
        if ($account -notmatch '^[A-Za-z0-9_][A-Za-z0-9_.-]*$') { return }
        $dest = "$account@$target"
        Write-Host "Checking OS on $dest port $port ..."
        $system = ssh.exe @options -T $dest 'uname -s'
        if ($LASTEXITCODE -eq 255) { Write-Host 'Check SSH host trust, keys and connectivity.'; return }
        if ($LASTEXITCODE -ne 0) {
            ssh.exe @options -T $dest 'cmd.exe /d /c ver'
            if ($LASTEXITCODE -ne 0) { return }
            $system = 'Windows'
            $source = Get-Content -Raw "$PSScriptRoot/scripts/windows.ps1"
            $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($source))
            $command = "powershell.exe -NoLogo -NoProfile -EncodedCommand $encoded"
        } elseif (@($system).Count -eq 1 -and $system -in 'Linux','Darwin','FreeBSD','OpenBSD','NetBSD') {
            $source = (Get-Content -Raw "$PSScriptRoot/scripts/unix.sh").Replace("`r","")
            if ($source.Contains("'")) { throw 'Unexpected shell quoting.' }
            $command = "sh -c '$source'"
            if ($PSVersionTable.PSVersion.Major -lt 7 -or $PSNativeCommandArgumentPassing -ne 'Standard' -and $PSNativeCommandArgumentPassing -ne 'Windows') {
                $command = $command.Replace('"','\"')
            }
        } else { Write-Host 'Unknown OS. Check login shell.'; return }
        Write-Host "Detected $system. Starting interactive setup."
        ssh.exe @options -tt $dest $command
        $status = $LASTEXITCODE
        if ($status -eq 42) { Write-Host 'Reconnect with an authorized administrator login.' }
        elseif ($status) { Write-Host 'Incomplete. Inspect host before retrying.' }
    } while ($status -eq 42)
}
while ($true) {
    Write-Host 'PYTHON  /  Runtime setup' -ForegroundColor Cyan
    Write-Host '  > [1] This machine'
    Write-Host '  > [2] Remote host over SSH'
    Write-Host '  > [0] Exit'
    switch (Read-Host 'Choose') {
        '1' {
            & "$PSScriptRoot/scripts/windows.ps1" -LocalSetup
            if ($LASTEXITCODE -eq 42) { Write-Host 'Reopen as an authorized administrator or choose SSH.' }
        }
        '2' { Start-RemoteSetup }
        '0' { return }
        '' { return }
        default { Write-Host 'Select 1, 2 or 0.' }
    }
}
