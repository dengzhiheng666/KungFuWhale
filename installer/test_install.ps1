#Requires -Version 5.1
<#
.SYNOPSIS
    End-to-end smoke test for the Kung Fu Whale installer.

.DESCRIPTION
    Installs the setup silently into a temporary folder, verifies the payload and shell
    integration, optionally starts the tray launcher and shuts it down again, then uninstalls and
    verifies cleanup. Intended for the build machine; it writes a temporary Add/Remove Programs
    entry and (unless -SkipShortcuts) desktop/Start Menu shortcuts, all removed by the test.

    The registry and shortcut steps need an elevated token because Setup itself now requires
    administrator rights. Run this script from an elevated PowerShell window; it will fail early
    with a clear message when the current window is not elevated.

    The DSH workspace sandbox is not suitable for this test; run it outside the agent sandbox.

.PARAMETER Setup
    Setup executable to test. Defaults to the newest dist\KungFuWhale-Setup-*.exe.

.PARAMETER Dir
    Temporary installation folder.

.PARAMETER SkillsDir
    Folder that receives the seeded local skill. Defaults to a disposable folder under TEMP so
    the smoke test never touches the real %USERPROFILE%\.kungfu\skills. When supplied explicitly,
    the caller owns that folder and it is not deleted by the test.

.PARAMETER SkipDeps
    Skip venv creation and pip (offline mode). The launcher test is skipped unless a runtime
    already exists or -PrepareVenv is used.

.PARAMETER PrepareVenv
    After installing with -SkipDeps, create a venv with --system-site-packages so the launcher can
    be exercised without network access.

.PARAMETER SkipShortcuts
    Do not create desktop/Start Menu shortcuts during the test.

.PARAMETER SkipLaunchTest
    Skip starting the tray launcher and the HTTP/shutdown checks.

.PARAMETER KeepInstall
    Leave the installation in place on success (for manual inspection).

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File installer\test_install.ps1 -SkipDeps -PrepareVenv
#>
[CmdletBinding()]
param(
    [string]$Setup,
    [string]$Dir,
    [string]$SkillsDir,
    [switch]$SkipDeps,
    [switch]$PrepareVenv,
    [switch]$SkipShortcuts,
    [switch]$SkipLaunchTest,
    [switch]$KeepInstall
)

$ErrorActionPreference = 'Stop'
$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this smoke test from an elevated PowerShell window: setup now requires administrator rights (requireAdministrator)."
}
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

function Write-Step {
    param([string]$Text)
    Write-Host ""
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Assert-True {
    param([bool]$Condition, [string]$Message)
    if (-not $Condition) { throw "ASSERTION FAILED: $Message" }
    Write-Host "  ok: $Message" -ForegroundColor DarkGreen
}

function Wait-Until {
    param([scriptblock]$Condition, [int]$TimeoutSeconds, [string]$Description)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $ready = & $Condition
        if ($ready) { return $true }
        Start-Sleep -Milliseconds 300
    }
    throw "Timed out after $TimeoutSeconds s waiting for $Description."
}

$root = Split-Path -Parent $PSScriptRoot
if (-not $Setup) {
    $candidates = Get-ChildItem -LiteralPath (Join-Path $root 'dist') -Filter 'KungFuWhale-Setup-*.exe' -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending
    if (-not $candidates) { throw 'No dist\KungFuWhale-Setup-*.exe found. Run installer\build.ps1 first.' }
    $Setup = $candidates[0].FullName
}
$Setup = [System.IO.Path]::GetFullPath($Setup)
if (-not (Test-Path -LiteralPath $Setup)) { throw "Setup executable not found: $Setup" }
$originalSetup = $Setup
# The DSH workspace sandbox denies HKCU writes for executables that live inside the workspace,
# so stage the installer in TEMP (where users normally run it) before testing shell integration.
$Setup = Join-Path $env:TEMP ('KungFuWhale-Setup-test-' + [Guid]::NewGuid().ToString('N').Substring(0, 8) + '.exe')
Copy-Item -LiteralPath $originalSetup -Destination $Setup -Force
if (-not $Dir) { $Dir = Join-Path $env:TEMP ('kungfu-whale-smoke-' + [Guid]::NewGuid().ToString('N').Substring(0, 8)) }
$Dir = [System.IO.Path]::GetFullPath($Dir)
$cleanupSkills = $false
if (-not $SkillsDir) {
    $SkillsDir = Join-Path $env:TEMP ('kungfu-whale-smoke-skills-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
    $cleanupSkills = $true
}
$SkillsDir = [System.IO.Path]::GetFullPath($SkillsDir)
$localSkillSources = @(Get-ChildItem -LiteralPath (Join-Path $root 'local_skills') -Directory -ErrorAction SilentlyContinue)
if ($localSkillSources.Count -ne 1) { throw "Expected exactly one bundled local skill under $root\local_skills." }
$localSkillName = $localSkillSources[0].Name
$seededSkill = Join-Path $SkillsDir $localSkillName
$log = Join-Path $env:TEMP ('kungfu-whale-smoke-' + [Guid]::NewGuid().ToString('N').Substring(0, 8) + '.log')
$registryKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\KungFuWhale'
$desktop = [Environment]::GetFolderPath('Desktop')
$programs = [Environment]::GetFolderPath('Programs')
$shortcutNames = @('Kung Fu Whale', '武鲸', 'Uninstall Kung Fu Whale', '卸载武鲸')

$installed = $false
$succeeded = $false
try {
    Write-Step "Installer: $Setup"
    Write-Host "Target:    $Dir"
    Write-Host "Skills:    $SkillsDir"
    Write-Host "Log:       $log"

    if (Test-Path -LiteralPath $Dir) { Remove-Item -LiteralPath $Dir -Recurse -Force }
    if (Test-Path -LiteralPath $registryKey) { Remove-Item -LiteralPath $registryKey -Recurse -Force }
    if ($cleanupSkills -and (Test-Path -LiteralPath $SkillsDir)) { Remove-Item -LiteralPath $SkillsDir -Recurse -Force }
    # Simulate leftovers from an older installer; the new setup must remove this legacy folder.
    New-Item -ItemType Directory -Force -Path (Join-Path $Dir 'builtin_skill_bundles\legacy') | Out-Null
    Set-Content -LiteralPath (Join-Path $Dir 'builtin_skill_bundles\legacy\old.txt') -Value 'legacy' -Encoding Ascii

    Write-Step 'Silent install'
    $arguments = @('/silent', "/dir=$Dir", "/skillsdir=$SkillsDir", '/nolaunch', "/log=$log")
    if ($SkipDeps) { $arguments += '/skipdeps' }
    if ($SkipShortcuts) { $arguments += @('/desktop=0', '/startmenu=0') }
    $process = Start-Process -FilePath $Setup -ArgumentList $arguments -Wait -PassThru
    Assert-True ($process.ExitCode -eq 0) "setup exited with code $($process.ExitCode)"
    $installed = $true

    Write-Step 'Verify payload'
    $requiredPayload = @(
        'app.py', 'index.html', 'server.py', 'requirements.txt', 'requirements-manim.txt',
        'chat_followups.py', 'command_runs.py', 'video_studio.py', 'video_studio.js',
        'video_html.py', 'video_delivery.py', 'video_web_render.cjs', 'package.json',
        'tools\computer_tools.py', 'docs\computer-use.md', 'docs\video-studio.md',
        'deepseek_tokenizer\tokenizer.json', 'manim_assets\ATTRIBUTION.md',
        'node_modules\gsap\dist\gsap.min.js', 'node_modules\playwright-core\package.json',
        'KungFuWhale.exe', 'uninstall.exe'
    )
    $requiredPayload += @(
        (Join-Path 'local_skills' (Join-Path $localSkillName 'SKILL.md')),
        (Join-Path 'local_skills' (Join-Path $localSkillName 'manifest.json'))
    )
    foreach ($relative in $requiredPayload) {
        Assert-True (Test-Path -LiteralPath (Join-Path $Dir $relative)) "installed $relative"
    }
    $launcher = Join-Path $Dir 'KungFuWhale.exe'
    $uninstaller = Join-Path $Dir 'uninstall.exe'

    Write-Step 'Verify local skill seed and legacy cleanup'
    Assert-True (-not (Test-Path -LiteralPath (Join-Path $Dir 'builtin_skill_bundles'))) 'legacy builtin_skill_bundles removed'
    Assert-True (Test-Path -LiteralPath (Join-Path $seededSkill 'SKILL.md')) 'local skill seeded with SKILL.md'
    Assert-True (Test-Path -LiteralPath (Join-Path $seededSkill 'manifest.json')) 'local skill seeded with manifest.json'

    Write-Step 'Verify Add/Remove Programs entry'
    $entry = Get-ItemProperty -LiteralPath $registryKey -ErrorAction SilentlyContinue
    Assert-True ($null -ne $entry) 'uninstall registry key exists'
    if ($entry) {
        Assert-True ($entry.InstallLocation -eq $Dir) 'registry InstallLocation matches'
        Assert-True (-not [string]::IsNullOrWhiteSpace($entry.DisplayName)) 'DisplayName is set'
        Assert-True (-not [string]::IsNullOrWhiteSpace($entry.DisplayVersion)) 'DisplayVersion is set'
        Assert-True ($entry.UninstallString -like "*$uninstaller*") 'UninstallString points at uninstall.exe'
    }

    if (-not $SkipShortcuts) {
        Write-Step 'Verify shortcuts'
        $desktopLink = Join-Path $desktop 'Kung Fu Whale.lnk'
        if (-not (Test-Path -LiteralPath $desktopLink)) { $desktopLink = Join-Path $desktop '武鲸.lnk' }
        $startLink = Join-Path $programs 'Kung Fu Whale.lnk'
        if (-not (Test-Path -LiteralPath $startLink)) { $startLink = Join-Path $programs '武鲸.lnk' }
        Assert-True (Test-Path -LiteralPath $desktopLink) 'desktop shortcut exists'
        Assert-True (Test-Path -LiteralPath $startLink) 'Start Menu shortcut exists'
    }

    $runtimePython = Join-Path $Dir 'runtime\Scripts\python.exe'
    if (-not $SkipDeps -and (Test-Path -LiteralPath $runtimePython)) {
        Write-Host '  dependencies installed by setup' -ForegroundColor DarkGray
    }
    elseif ($PrepareVenv -and -not (Test-Path -LiteralPath $runtimePython)) {
        Write-Step 'Prepare test venv (system site packages)'
        $py = (Get-Command py.exe -ErrorAction SilentlyContinue)
        if (-not $py) { $py = (Get-Command python.exe -ErrorAction SilentlyContinue) }
        if (-not $py) { throw 'Python is required for -PrepareVenv.' }
        $venvArgs = @('-m', 'venv', '--system-site-packages', (Join-Path $Dir 'runtime'))
        if ($py.Name -eq 'py.exe') { & $py.Source '-3.13' @venvArgs } else { & $py.Source @venvArgs }
        Assert-True ((Test-Path -LiteralPath $runtimePython)) 'test venv created'
    }

    if (-not $SkipLaunchTest -and (Test-Path -LiteralPath $runtimePython)) {
        Write-Step 'Launch tray app and verify HTTP service'
        $existing = Get-NetTCPConnection -LocalPort 8888 -State Listen -ErrorAction SilentlyContinue
        if ($existing) { throw 'Port 8888 is already in use; stop the running app before the launch test.' }

        $tray = Start-Process -FilePath $launcher -ArgumentList '--no-open' -PassThru
        $ping = 'http://127.0.0.1:8888/api/ping'
        Wait-Until -TimeoutSeconds 60 -Description 'the local service to answer /api/ping' -Condition {
            try {
                $response = Invoke-WebRequest -Uri $ping -UseBasicParsing -TimeoutSec 2
                return $response.StatusCode -eq 200
            }
            catch { return $false }
        }
        Write-Host '  service is up' -ForegroundColor DarkGreen

        $tokenFile = Join-Path $Dir 'logs\shutdown.token'
        Assert-True (Test-Path -LiteralPath $tokenFile) 'shutdown token was written'
        $token = (Get-Content -LiteralPath $tokenFile -Raw).Trim()

        Write-Step 'Request graceful shutdown with the token'
        $response = Invoke-WebRequest -Uri 'http://127.0.0.1:8888/api/shutdown' -Method Post -Headers @{ 'X-KFW-Token' = $token } -UseBasicParsing -TimeoutSec 10
        Assert-True ($response.StatusCode -eq 200) 'shutdown accepted'
        Wait-Until -TimeoutSeconds 20 -Description 'the service to stop' -Condition {
            try { Invoke-WebRequest -Uri $ping -UseBasicParsing -TimeoutSec 1 | Out-Null; return $false }
            catch { return $true }
        }
        Write-Host '  service stopped' -ForegroundColor DarkGreen

        $quit = Start-Process -FilePath $launcher -ArgumentList '--quit' -Wait -PassThru
        Assert-True ($quit.ExitCode -eq 0) 'tray launcher exited cleanly'
        Start-Sleep -Milliseconds 500
        $trayAlive = Get-Process -Id $tray.Id -ErrorAction SilentlyContinue
        Assert-True ($null -eq $trayAlive) 'tray process is gone'
    }
    else {
        Write-Host '  launcher test skipped (no runtime; use -PrepareVenv)' -ForegroundColor Yellow
    }

    if (-not $KeepInstall) {
        Write-Step 'Silent uninstall and verify cleanup'
        $uninstall = Start-Process -FilePath $uninstaller -ArgumentList @('/uninstall', '/silent') -Wait -PassThru
        Assert-True ($uninstall.ExitCode -eq 0) "uninstaller exited with code $($uninstall.ExitCode)"
        Wait-Until -TimeoutSeconds 60 -Description 'the installation folder to be removed' -Condition {
            return -not (Test-Path -LiteralPath $Dir)
        }
        Assert-True (-not (Test-Path -LiteralPath $registryKey)) 'uninstall registry key removed'
        Assert-True (Test-Path -LiteralPath (Join-Path $seededSkill 'SKILL.md')) 'uninstall kept the user-owned local skill'
        foreach ($name in $shortcutNames) {
            $link = Join-Path $desktop ($name + '.lnk')
            Assert-True (-not (Test-Path -LiteralPath $link)) "desktop shortcut '$name' removed"
        }
        $installed = $false
    }
    else {
        Write-Host '  installation kept for inspection (-KeepInstall)' -ForegroundColor Yellow
    }

    $succeeded = $true
    Write-Host ""
    Write-Host 'SMOKE TEST PASSED' -ForegroundColor Green
}
catch {
    Write-Host ""
    Write-Host "SMOKE TEST FAILED: $($_.Exception.Message)" -ForegroundColor Red
    if (Test-Path -LiteralPath $log) {
        Write-Host "--- setup log tail ---" -ForegroundColor DarkGray
        Get-Content -LiteralPath $log -Tail 25 | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkGray }
    }
    exit 1
}
finally {
    try { if ($Setup -ne $originalSetup -and (Test-Path -LiteralPath $Setup)) { Remove-Item -LiteralPath $Setup -Force } } catch { }
    if ($cleanupSkills) { try { if (Test-Path -LiteralPath $SkillsDir) { Remove-Item -LiteralPath $SkillsDir -Recurse -Force } } catch { } }
    if (-not $succeeded -and $installed -and -not $KeepInstall) {
        Write-Host 'Best-effort cleanup after failure...' -ForegroundColor Yellow
        try {
            if (Test-Path -LiteralPath $uninstaller) {
                Start-Process -FilePath $uninstaller -ArgumentList @('/uninstall', '/silent') -Wait | Out-Null
            }
            else {
                Remove-Item -LiteralPath $Dir -Recurse -Force -ErrorAction SilentlyContinue
            }
        }
        catch { }
        try { if (Test-Path -LiteralPath $registryKey) { Remove-Item -LiteralPath $registryKey -Recurse -Force } } catch { }
        foreach ($name in $shortcutNames) {
            try { Remove-Item -LiteralPath (Join-Path $desktop ($name + '.lnk')) -Force -ErrorAction SilentlyContinue } catch { }
            try { Remove-Item -LiteralPath (Join-Path $programs ($name + '.lnk')) -Force -ErrorAction SilentlyContinue } catch { }
        }
        Get-Process -Name 'KungFuWhale' -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$Dir*" } | Stop-Process -Force -ErrorAction SilentlyContinue
    }
}
