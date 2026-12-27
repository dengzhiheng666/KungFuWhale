#Requires -Version 5.1
<#
.SYNOPSIS
    Build the Kung Fu Whale Windows installer (KungFuWhale-Setup-<version>.exe).

.DESCRIPTION
    Produces a self-contained Windows setup executable that:
      * requests administrator rights and installs to a chosen folder (Program Files or any drive),
      * requires Python 3.12+ on the target machine (chosen/detected at install time),
      * creates an isolated venv and installs requirements.txt from PyPI or a China mirror,
      * installs the tray launcher, shortcuts, Add/Remove Programs entry and uninstaller.

    The setup exe embeds the application payload plus the compiled tray launcher. Only the
    .NET Framework compiler (csc.exe, part of Windows) and, for icon regeneration, Python with
    Pillow are required — no network access or Inno Setup/NSIS installation is needed.

.PARAMETER Version
    Override the version from pyproject.toml.

.PARAMETER OutputDir
    Output directory (default: <repo>\dist).

.PARAMETER RebuildIcon
    Re-render installer/assets/app.ico from whale-logo.svg using a headless browser + Pillow.

.EXAMPLE
    .\installer\build.ps1
    .\installer\build.ps1 -Version 0.3.1 -RebuildIcon
#>
[CmdletBinding()]
param(
    [string]$Version,
    [string]$OutputDir,
    [switch]$RebuildIcon,
    [switch]$IconOnly,
    [string]$PfxPath,
    [string]$PfxPassword,
    [string]$CertificateThumbprint,
    [string]$TimestampUrl = 'http://timestamp.digicert.com',
    [switch]$NoTimestamp,
    [switch]$AllowUntrustedSignature
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$installerDir = $PSScriptRoot
$root = Split-Path -Parent $installerDir
$buildDir = Join-Path $installerDir 'build'
$distDir = if ($OutputDir) { [System.IO.Path]::GetFullPath($OutputDir) } else { Join-Path $root 'dist' }
$manifest = Join-Path $installerDir 'assets\app.manifest'
$setupManifest = Join-Path $installerDir 'assets\setup.manifest'
$iconPath = Join-Path $installerDir 'assets\app.ico'

function Write-Step {
    param([string]$Text)
    Write-Host ""
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Invoke-Csc {
    param([string[]]$Arguments, [string]$What)
    $csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    if (-not (Test-Path $csc)) {
        $csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe'
    }
    if (-not (Test-Path $csc)) { throw 'csc.exe (.NET Framework 4.x compiler) was not found.' }
    & $csc @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$What failed with csc exit code $LASTEXITCODE." }
}

function Get-ProjectVersion {
    $pyproject = Join-Path $root 'pyproject.toml'
    if (-not (Test-Path $pyproject)) { throw "pyproject.toml not found at $pyproject" }
    $match = [regex]::Match((Get-Content -Raw -LiteralPath $pyproject), '(?m)^version\s*=\s*"([^"]+)"')
    if (-not $match.Success) { throw 'Could not read the version from pyproject.toml.' }
    return $match.Groups[1].Value
}

function Get-NumericVersion {
    param([string]$Text)
    $match = [regex]::Match($Text, '^(\d+)\.(\d+)\.(\d+)')
    if (-not $match.Success) { throw "Version '$Text' is not a compatible semantic version (expected x.y.z)." }
    return "$($match.Groups[1].Value).$($match.Groups[2].Value).$($match.Groups[3].Value).0"
}

function Find-Browser {
    $candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'),
        (Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe'),
        (Join-Path $env:ProgramFiles 'Google\Chrome\Application\chrome.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Google\Chrome\Application\chrome.exe')
    )
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path $candidate)) { return $candidate }
    }
    return $null
}

function Find-Python {
    $command = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $command = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    return $null
}

function Find-SignTool {
    $command = Get-Command signtool.exe -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $roots = @(
        (Join-Path ${env:ProgramFiles(x86)} 'Windows Kits\10\bin'),
        (Join-Path $env:ProgramFiles 'Windows Kits\10\bin')
    )
    foreach ($root in $roots) {
        if (-not (Test-Path $root)) { continue }
        $versions = Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending
        foreach ($version in $versions) {
            $candidate = Join-Path $version.FullName 'x64\signtool.exe'
            if (Test-Path $candidate) { return $candidate }
        }
    }
    return $null
}

function Invoke-IconRender {
    param([string]$Destination)

    if (Test-Path $Destination) { return }
    $python = Find-Python
    if (-not $python) {
        throw 'Python with Pillow is required once to generate installer/assets/app.ico. Install Pillow (pip install pillow) or pass an existing icon.'
    }
    & $python -c "import PIL" 2>$null
    if ($LASTEXITCODE -ne 0) { throw 'Pillow is required once to generate installer/assets/app.ico (pip install pillow).' }

    $rendered = $null
    $browser = Find-Browser
    $preview = Join-Path $buildDir 'icon-preview.png'
    if ($browser) {
        try {
            $svg = (Join-Path $root 'whale-logo.svg') -replace '\\', '/'
            $html = @"
<!doctype html>
<html><head><meta charset="utf-8"><style>
html,body{margin:0;width:512px;height:512px;overflow:hidden;background:#111315;}
.tile{width:512px;height:512px;display:flex;align-items:center;justify-content:center;}
img{width:440px;height:307px;filter:brightness(0) invert(1);opacity:.98;}
</style></head>
<body><div class="tile"><img src="file:///$svg" alt=""></div></body></html>
"@
            $htmlPath = Join-Path $buildDir 'icon.html'
            Set-Content -LiteralPath $htmlPath -Value $html -Encoding UTF8
            $profile = Join-Path $buildDir 'browser-profile'
            New-Item -ItemType Directory -Force -Path $profile | Out-Null
            $arguments = @(
                '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
                '--hide-scrollbars', '--window-size=512,512', '--force-device-scale-factor=1',
                '--virtual-time-budget=2500', "--user-data-dir=$profile",
                "--screenshot=$preview", "file:///$($htmlPath -replace '\\', '/')"
            )
            $process = Start-Process -FilePath $browser -ArgumentList $arguments -Wait -PassThru -NoNewWindow
            if ((Test-Path $preview) -and ((Get-Item $preview).Length -gt 1000)) { $rendered = $preview }
            else { Write-Warning "Headless browser did not produce a screenshot (exit $($process.ExitCode)); using fallback icon." }
        }
        catch {
            Write-Warning "Icon rendering failed: $($_.Exception.Message). Using fallback icon."
        }
    }

    $script = Join-Path $installerDir 'make_icon.py'
    $png = Join-Path $installerDir 'assets\app-256.png'
    if ($rendered) {
        & $python $script $rendered $Destination $png
    }
    else {
        & $python $script '--fallback' $Destination $png
    }
    if ($LASTEXITCODE -ne 0) { throw 'Icon generation failed.' }
    Write-Host "Icon: $Destination" -ForegroundColor DarkGray
}

function Invoke-Sign {
    param([string]$Path)
    if (-not $script:signConfigured) { return }
    if (-not $script:signTool) { throw 'Code signing was requested but signtool.exe was not found.' }
    $arguments = @('sign', '/fd', 'SHA256')
    if ($script:TimestampUrl) { $arguments += @('/td', 'SHA256', '/tr', $script:TimestampUrl) }
    if ($script:CertificateThumbprint) {
        $arguments += @('/sha1', $script:CertificateThumbprint)
    }
    else {
        $arguments += @('/f', $script:PfxPath)
        if ($script:PfxPassword) { $arguments += @('/p', $script:PfxPassword) }
    }
    $arguments += $Path
    & $script:signTool @arguments
    if ($LASTEXITCODE -ne 0) { throw "signtool failed for $Path (exit $LASTEXITCODE)." }
    $signature = Get-AuthenticodeSignature -FilePath $Path
    if ($signature.Status -ne 'Valid') {
        if (-not $script:AllowUntrustedSignature) {
            throw "Signature verification failed for ${Path}: $($signature.StatusMessage)"
        }
        Write-Warning "Signature for $Path is not trusted ($($signature.Status)); allowed by -AllowUntrustedSignature (test builds only)."
    }
    Write-Host "Signed: $Path" -ForegroundColor DarkGray
}

# ---------------------------------------------------------------------------------------------
Write-Step 'Preparing build'
if (-not $Version) { $Version = Get-ProjectVersion }
$numericVersion = Get-NumericVersion $Version
if (-not (Test-Path $manifest)) { throw "Missing manifest: $manifest" }
if (-not (Test-Path $setupManifest)) { throw "Missing setup manifest: $setupManifest" }

$script:signConfigured = [bool]($PfxPath -or $CertificateThumbprint)
$script:AllowUntrustedSignature = [bool]$AllowUntrustedSignature
$script:signTool = $null
if ($NoTimestamp) { $TimestampUrl = '' }
if ($PfxPath) { $PfxPath = (Resolve-Path -LiteralPath $PfxPath).Path }
if ($script:signConfigured) {
    if ($PfxPath -and -not (Test-Path -LiteralPath $PfxPath)) { throw "PFX file not found: $PfxPath" }
    $script:signTool = Find-SignTool
    if (-not $script:signTool) { throw 'signtool.exe was not found. Install the Windows SDK or use -TimestampUrl "" with an available signer.' }
    if (-not $TimestampUrl) { Write-Warning 'Code signing without a timestamp server; signatures will expire with the certificate.' }
}
else {
    Write-Warning 'No code-signing certificate supplied. Windows Smart App Control blocks unsigned installers on SAC-enabled machines; use -PfxPath or -CertificateThumbprint for a signed build.'
}

if (Test-Path $buildDir) { Remove-Item -LiteralPath $buildDir -Recurse -Force }
New-Item -ItemType Directory -Force -Path $buildDir, $distDir | Out-Null
Write-Host "Version: $Version"
Write-Host "Output:  $distDir"

Write-Step 'Preparing icon and version metadata'
if ($RebuildIcon -and (Test-Path -LiteralPath $iconPath)) { Remove-Item -LiteralPath $iconPath -Force }
Invoke-IconRender -Destination $iconPath
if ($IconOnly) {
    Write-Host "Icon ready: $iconPath" -ForegroundColor Green
    exit 0
}

$versionInfo = @"
using System.Reflection;
[assembly: AssemblyTitle("Kung Fu Whale")]
[assembly: AssemblyProduct("Kung Fu Whale")]
[assembly: AssemblyDescription("Kung Fu Whale - local DeepSeek AI coding assistant")]
[assembly: AssemblyCompany("Kung Fu Whale contributors")]
[assembly: AssemblyCopyright("Copyright (c) 2026 Kung Fu Whale contributors")]
[assembly: AssemblyVersion("$numericVersion")]
[assembly: AssemblyFileVersion("$numericVersion")]
[assembly: AssemblyInformationalVersion("$Version")]
namespace KungFuWhale { internal static class BuildInfo { public const string Version = "$Version"; } }
"@
$versionInfoPath = Join-Path $buildDir 'VersionInfo.cs'
Set-Content -LiteralPath $versionInfoPath -Value $versionInfo -Encoding UTF8

Write-Step 'Staging application payload'
$payload = Join-Path $buildDir 'payload'
if (Test-Path -LiteralPath $payload) { Remove-Item -LiteralPath $payload -Recurse -Force }
New-Item -ItemType Directory -Force -Path $payload | Out-Null

$rootFiles = @(
    'agent.py', 'api_template.py', 'app.py', 'asr_api.py', 'builtin_skills.py', 'chat_followups.py',
    'checkpoints.py', 'command_runs.py', 'common.py', 'config.py', 'deepseek_tokens.py',
    'files_api.py', 'generation_gate.py', 'history_recovery.py', 'html_preview.py',
    'notebook.py', 'notebook_driver.py', 'notebook_langs.py', 'notebook_magics.py',
    'python_env.py', 'read_limit.py', 'server.py', 'session.py', 'skills.py',
    'studio_ai.py', 'studio_catalog.py', 'studio_data.py', 'studio_demo.py',
    'system_prompts.py', 'tts_api.py', 'updates.py', 'usage_costs.py',
    'video_continuity.py', 'video_delivery.py', 'video_director.py', 'video_html.py',
    'video_manim.py', 'video_media.py', 'video_minimax.py', 'video_prompt_consult.py',
    'video_prompting.py', 'video_review.py', 'video_studio.py', 'video_subtitles.py',
    'video_templates.py', 'workspace_ops.py', 'workspace_watch.py',
    'index.html', 'studio.css', 'studio.js', 'studio_layout.js', 'studio_charts.js',
    'studio_i18n.js', 'studio_zh.js', 'video_studio.css', 'video_studio.js',
    'video_web.css', 'video_web_render.cjs', 'video_web_runtime.js',
    'package.json', 'package-lock.json', 'requirements-manim.txt',
    'whale-logo.svg', 'requirements.txt', 'requirements-data.txt', 'pyproject.toml',
    'LICENSE', 'NOTICE', 'PRIVACY.md', 'CODE_SIGNING.md', 'CHANGELOG.md', 'README.md',
    'README_en.md', '.env.example'
)
foreach ($name in $rootFiles) {
    $source = Join-Path $root $name
    if (-not (Test-Path -LiteralPath $source)) { throw "Missing application file: $source" }
    Copy-Item -LiteralPath $source -Destination $payload -Force
}
$localSkillsDir = Join-Path $root 'local_skills'
if (-not (Test-Path -LiteralPath $localSkillsDir -PathType Container)) { throw "Missing local skills folder: $localSkillsDir" }
Copy-Item -LiteralPath $localSkillsDir -Destination $payload -Recurse -Force
# These are installer seeds for user-owned local skills, never built-ins. Keep caches out of the payload.
Get-ChildItem -LiteralPath (Join-Path $payload 'local_skills') -Recurse -Directory -Force -Filter '__pycache__' -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force
Get-ChildItem -LiteralPath (Join-Path $payload 'local_skills') -Recurse -File -Force -Filter '*.pyc' -ErrorAction SilentlyContinue |
    Remove-Item -Force
$deepseekTokenizerDir = Join-Path $root 'deepseek_tokenizer'
if (-not (Test-Path -LiteralPath $deepseekTokenizerDir -PathType Container)) { throw "Missing vendored DeepSeek tokenizer folder: $deepseekTokenizerDir" }
Copy-Item -LiteralPath $deepseekTokenizerDir -Destination $payload -Recurse -Force
$manimAssetsDir = Join-Path $root 'manim_assets'
if (-not (Test-Path -LiteralPath $manimAssetsDir -PathType Container)) { throw "Missing Manim assets folder: $manimAssetsDir" }
Copy-Item -LiteralPath $manimAssetsDir -Destination $payload -Recurse -Force
New-Item -ItemType Directory -Force -Path (Join-Path $payload 'tools') | Out-Null
Get-ChildItem -LiteralPath (Join-Path $root 'tools') -Filter '*.py' -File | ForEach-Object {
    Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $payload 'tools') -Force
}
$docsDir = Join-Path $payload 'docs'
New-Item -ItemType Directory -Force -Path $docsDir | Out-Null
foreach ($name in @('computer-use.md', 'data-studio.md', 'skills.md', 'command-runs.md', 'process-groups.md', 'video-studio.md')) {
    $source = Join-Path $root "docs\$name"
    if (-not (Test-Path -LiteralPath $source)) { throw "Missing documentation file: $source" }
    Copy-Item -LiteralPath $source -Destination $docsDir -Force
}
$nodePayloadDir = Join-Path $payload 'node_modules'
New-Item -ItemType Directory -Force -Path $nodePayloadDir | Out-Null
foreach ($package in @('gsap', 'playwright-core')) {
    $source = Join-Path $root "node_modules\$package"
    if (-not (Test-Path -LiteralPath $source -PathType Container)) {
        throw "Missing Node dependency: $source. Run 'npm ci' in the repository root before building."
    }
    Copy-Item -LiteralPath $source -Destination $nodePayloadDir -Recurse -Force
}
$requiredPayload = @(
    'chat_followups.py', 'command_runs.py', 'usage_costs.py', 'server.py', 'index.html',
    'video_studio.py', 'video_studio.js', 'video_studio.css', 'video_html.py',
    'video_delivery.py', 'video_web_render.cjs', 'video_web_runtime.js', 'video_web.css',
    'workspace_ops.py', 'workspace_watch.py', 'deepseek_tokenizer\tokenizer.json',
    'manim_assets\ATTRIBUTION.md', 'node_modules\gsap\dist\gsap.min.js',
    'node_modules\playwright-core\package.json', 'docs\video-studio.md', 'docs\command-runs.md'
)
foreach ($relative in $requiredPayload) {
    if (-not (Test-Path -LiteralPath (Join-Path $payload $relative))) {
        throw "Installer payload is missing required file: $relative"
    }
}
$localSkillDirs = @(Get-ChildItem -LiteralPath (Join-Path $payload 'local_skills') -Directory -ErrorAction SilentlyContinue)
if ($localSkillDirs.Count -eq 0) { throw 'Installer payload is missing local skill seeds.' }
foreach ($skillDir in $localSkillDirs) {
    foreach ($requiredFile in @('SKILL.md', 'manifest.json', 'VERSION')) {
        $relative = Join-Path (Join-Path 'local_skills' $skillDir.Name) $requiredFile
        if (-not (Test-Path -LiteralPath (Join-Path $payload $relative))) {
            throw "Installer payload is missing required local skill file: $relative"
        }
    }
}
Write-Host ("Staged {0} application files." -f (Get-ChildItem -LiteralPath $payload -Recurse -File).Count)

Write-Step 'Compiling tray launcher'
$launcherOut = Join-Path $payload 'KungFuWhale.exe'
$launcherArgs = @(
    '/nologo', '/target:winexe', '/codepage:65001', '/optimize+',
    "/win32icon:$iconPath", "/win32manifest:$manifest",
    "/resource:$iconPath,app.ico",
    '/r:System.dll', '/r:System.Core.dll', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll',
    "/out:$launcherOut",
    (Join-Path $installerDir 'src\Shared.cs'),
    (Join-Path $installerDir 'src\Launcher.cs'),
    $versionInfoPath
)
Invoke-Csc -Arguments $launcherArgs -What 'Tray launcher compilation'
Invoke-Sign -Path $launcherOut

Write-Step 'Packaging payload'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$payloadZip = Join-Path $buildDir 'payload.zip'
if (Test-Path $payloadZip) { Remove-Item -LiteralPath $payloadZip -Force }
[System.IO.Compression.ZipFile]::CreateFromDirectory($payload, $payloadZip, [System.IO.Compression.CompressionLevel]::Optimal, $false)
Write-Host ("Payload archive: {0:N1} MB" -f ((Get-Item $payloadZip).Length / 1MB))

Write-Step 'Compiling setup executable'
$setupName = "KungFuWhale-Setup-$Version.exe"
$setupPath = Join-Path $distDir $setupName
$licensePath = Join-Path $root 'LICENSE'
$setupArgs = @(
    '/nologo', '/target:winexe', '/codepage:65001', '/optimize+',
    "/win32icon:$iconPath", "/win32manifest:$setupManifest",
    '/r:System.dll', '/r:System.Core.dll', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll',
    '/r:System.IO.Compression.dll',
    "/resource:$payloadZip,payload.zip",
    "/resource:$iconPath,app.ico",
    "/resource:$(Join-Path $installerDir 'assets\app-256.png'),app-256.png",
    "/resource:$licensePath,LICENSE",
    "/out:$setupPath",
    (Join-Path $installerDir 'src\Shared.cs'),
    (Join-Path $installerDir 'src\Setup.cs'),
    (Join-Path $installerDir 'src\Wizard.cs'),
    $versionInfoPath
)
Invoke-Csc -Arguments $setupArgs -What 'Setup compilation'
Invoke-Sign -Path $setupPath

Write-Step 'Writing checksum'
$hash = (Get-FileHash -LiteralPath $setupPath -Algorithm SHA256).Hash
$checksum = "$hash  $setupName"
Set-Content -LiteralPath "$setupPath.sha256" -Value $checksum -Encoding Ascii

$signature = Get-AuthenticodeSignature -FilePath $setupPath
$built = [ordered]@{
    product            = 'Kung Fu Whale'
    version            = $Version
    file               = $setupName
    sha256             = $hash
    size               = (Get-Item -LiteralPath $setupPath).Length
    signed             = [bool]($signature.Status -eq 'Valid')
    signature_status   = [string]$signature.Status
    signer_thumbprint  = if ($signature.SignerCertificate) { [string]$signature.SignerCertificate.Thumbprint } else { '' }
    signer_subject     = if ($signature.SignerCertificate) { [string]$signature.SignerCertificate.Subject } else { '' }
    built_at           = (Get-Date).ToUniversalTime().ToString('o')
}
$buildInfoPath = "$setupPath.build.json"
$built | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $buildInfoPath -Encoding UTF8

$sizeMb = [Math]::Round((Get-Item $setupPath).Length / 1MB, 2)
Write-Host ""
Write-Host "Build complete." -ForegroundColor Green
Write-Host "  Installer : $setupPath ($sizeMb MB)"
Write-Host "  SHA-256   : $hash"
Write-Host "  Checksum  : $setupPath.sha256"
Write-Host "  Metadata  : $buildInfoPath"
Write-Host ""
Write-Host "Next: run the installer (UAC prompt), or smoke-test from an elevated PowerShell:" -ForegroundColor DarkGray
Write-Host "  powershell -ExecutionPolicy Bypass -File installer\test_install.ps1 -SkipDeps" -ForegroundColor DarkGray
exit 0
