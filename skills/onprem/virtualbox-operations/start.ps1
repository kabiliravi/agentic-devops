# Start directly in Windows PowerShell or PowerShell 7. No Bash dependency.
$ErrorActionPreference = 'Stop'
$LaunchArguments = $args
$BaseDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path

$StyledConsole = -not ([Console]::IsOutputRedirected -or $env:NO_COLOR -or $env:VBOX_PLAIN -or $env:TERM -eq 'dumb')
function Show-SetupOption([string]$Key, [int]$CodePoint, [string]$Label) {
    $Icon = ''
    if ($StyledConsole -and -not $env:VBOX_ASCII) {
        $Icon = [char]::ConvertFromUtf32($CodePoint) + '  '
    }
    Write-Host "$Key  $Icon$Label"
}

function Show-SetupProgress([string]$Phase, [int]$Stage) {
    if ($StyledConsole) {
        Write-Host "[$Stage/3] $Phase" -ForegroundColor Cyan
        if (-not $env:VBOX_NO_SPINNER) {
            Write-Progress -Activity 'Python setup' -Status $Phase -PercentComplete -1
        }
    }
}

function Find-WorkflowPython {
    $candidates = @()
    foreach ($name in @('py.exe','python.exe','python3.exe')) {
        $app = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($app -and $app.Path -notmatch '\\Microsoft\\WindowsApps\\python3?\.exe$') {
            $candidates += $app.Path
        }
    }
    foreach ($folder in @("$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles")) {
        $candidates += @(Get-ChildItem "$folder\Python3*\python.exe" -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending | ForEach-Object { $_.FullName })
    }
    foreach ($candidate in $candidates) {
        $prefix = @()
        if ([IO.Path]::GetFileName($candidate) -eq 'py.exe') { $prefix = @('-3') }
        try {
            & $candidate @prefix -B -E -s -c 'import sys,ssl;sys.exit(sys.version_info < (3,8))' 2>$null
            if ($LASTEXITCODE -eq 0) { return $candidate }
        } catch { continue }
    }
}

function Install-WorkflowPython {
    if ([Environment]::OSVersion.Version -lt [version]'6.3') {
        Write-Host 'Legacy Windows needs an approved compatible runtime. Python 3.8 is obsolete.'
        Write-Host 'Use a supported workstation or an administrator-provisioned legacy image.'
        Write-Host 'https://www.python.org/downloads/release/python-3810/'
        return
    }
    $arch = $env:PROCESSOR_ARCHITECTURE
    if ($env:PROCESSOR_ARCHITEW6432) { $arch = $env:PROCESSOR_ARCHITEW6432 }
    switch ($arch) {
        'AMD64' { $suffix = '-amd64'; $expected = '5da012101ba2e17113a9a1cd901e9ce1441086f2b7ecb5de06ec94163899a190' }
        'ARM64' { $suffix = '-arm64'; $expected = '3089a1977c32b26f5078e5a7d0285b7a861b8c96250c5dac3b6af59fbe9e9a75' }
        'x86' { $suffix = ''; $expected = '91cd5b0293162e11c5599f80dc5bd14658cf086c8234a3117b58cfcb93c4eff3' }
        default { throw 'Unsupported Windows processor architecture.' }
    }
    $source = "https://www.python.org/ftp/python/3.13.17/python-3.13.17$suffix.exe"
    Write-Host "Download $source, check SHA-256 and Authenticode, then install for your account and update PATH."
    if ((Read-Host 'Type INSTALL to proceed') -cne 'INSTALL') { return }
    $file = Join-Path ([IO.Path]::GetTempPath()) ("agentic-" + [guid]::NewGuid().ToString() + ".exe")
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Show-SetupProgress 'Downloading the Python installer' 1
        $client = New-Object Net.WebClient
        try { $client.DownloadFile($source, $file) } finally { $client.Dispose() }
        Show-SetupProgress 'Checking SHA-256 and publisher' 2
        $hash = Get-FileHash -Algorithm SHA256 -LiteralPath $file
        $sig = Get-AuthenticodeSignature -FilePath $file
        if ($hash.Hash -ne $expected -or $sig.Status -ne 'Valid' -or
            $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
            throw 'Installer validation failed. No installer executed.'
        }
        Show-SetupProgress 'Installing Python for this account' 3
        $process = Start-Process -FilePath $file -ArgumentList '/quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_launcher=0' -PassThru -Wait
        if ($process.ExitCode -ne 0) { throw "Installer returned $($process.ExitCode). Review Windows installation logs." }
    } finally {
        if ($StyledConsole -and -not $env:VBOX_NO_SPINNER) { Write-Progress -Activity 'Python setup' -Completed }
        if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
    }
}

while (-not ($pythonExe = Find-WorkflowPython)) {
    if ($StyledConsole) { Write-Host 'VirtualBox Operations  |  Python setup' -ForegroundColor Cyan }
    Write-Host 'Python 3.8+ with TLS is required.'
    Show-SetupOption '1' 0x1F4E5 'Download and install Python'
    Show-SetupOption '2' 0x1F504 'Check again'
    Show-SetupOption '3' 0x1F4D6 'Show setup help'
    Show-SetupOption '0' 0x1F6AA 'Exit'
    $answer = Read-Host 'Choose'
    if ($answer -eq '0' -or -not $answer) { exit 0 }
    if ($answer -eq '3') { Write-Host 'https://www.python.org/downloads/windows/ - use an approved Python installation with PATH enabled.' }
    if ($answer -eq '1') {
        try { Install-WorkflowPython } catch { Write-Warning $_.Exception.Message }
    }
}
$prefix = @()
if ([IO.Path]::GetFileName($pythonExe) -eq 'py.exe') { $prefix = @('-3') }
& $pythonExe @prefix -B -E -s (Join-Path $BaseDirectory 'scripts\workflow.py') @LaunchArguments
exit $LASTEXITCODE
