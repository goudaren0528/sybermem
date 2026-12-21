# SyberMem - Remote Install (no clone needed)
# Usage: irm https://raw.githubusercontent.com/goudaren0528/sybermem/main/scripts/install-remote.ps1 | iex

$ErrorActionPreference = "Stop"

$Repo = "goudaren0528/sybermem"
$Branch = "main"
$ZipUrl = "https://github.com/$Repo/archive/$Branch.zip"
$ArchivePrefix = "sybermem-$Branch"
$LauncherDir = Join-Path $env:USERPROFILE ".claude\sybermem"
$LauncherPath = Join-Path $LauncherDir "launch_record_change_on_stop.py"
$UnifiedLauncherPath = Join-Path $LauncherDir "launch_hook.py"
$ClaudePython = $null
foreach ($candidate in @("python", "python3")) {
    $found = Get-Command $candidate -ErrorAction SilentlyContinue
    if (-not $found) { continue }
    try {
        $reported = & $candidate -c 'import os,sys; p=os.path.realpath(sys.executable); assert os.path.isabs(p) and os.path.isfile(p) and p.lower().endswith(chr(46)+chr(101)+chr(120)+chr(101)); print(p)' 2>$null
        if ($LASTEXITCODE -ne 0) { continue }
        $exe = [string]($reported | Select-Object -Last 1)
        if (-not [System.IO.Path]::IsPathRooted($exe) -or -not $exe.EndsWith(".exe", [System.StringComparison]::OrdinalIgnoreCase) -or -not (Test-Path -LiteralPath $exe -PathType Leaf)) { continue }
        & $exe -c 'import sys; sys.exit(0)' 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $ClaudePython = $exe; break }
    } catch { continue }
}
if (-not $ClaudePython) { throw "No working real Python executable (python/python3); Claude runtime not verified" }
$SessionLauncherPath = Join-Path $LauncherDir "launch_session_start_context.py"
$ManifestPath = Join-Path $LauncherDir "managed-install.json"
$RemoverPath = Join-Path $LauncherDir "safe-managed-remove.py"
$CliDir = Join-Path $LauncherDir "cli"
$CliVenv = Join-Path $CliDir "venv"
$CliWrapper = Join-Path $CliDir "sybermem.cmd"
$OpenCodePluginDir = Join-Path $env:USERPROFILE ".config\opencode\plugins"

$Targets = @(
    @{ Path = Join-Path $env:USERPROFILE ".claude\skills"; Label = "Claude Code" }
    @{ Path = Join-Path $env:USERPROFILE ".config\opencode\skills"; Label = "OpenCode" }
    @{ Path = Join-Path $env:USERPROFILE ".agents\skills"; Label = "Codex" }
)

Write-Host "=== SyberMem Remote Install ==="
Write-Host ""

$TmpDir = Join-Path ([System.IO.Path]::GetTempPath()) ("sybermem-install-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Path $TmpDir -Force | Out-Null

try {
    Write-Host "Downloading from GitHub..."
    $ZipFile = Join-Path $TmpDir "repo.zip"
    Invoke-WebRequest -Uri $ZipUrl -OutFile $ZipFile -UseBasicParsing

    Expand-Archive -Path $ZipFile -DestinationPath $TmpDir -Force

    $ArchiveRoot = Join-Path $TmpDir $ArchivePrefix
    $SkillsSrc = Join-Path $TmpDir "$ArchivePrefix\packages\claude-skills"
    $LauncherSource = Join-Path $TmpDir "$ArchivePrefix\scripts\global-stop-hook-launcher.py"
    $UnifiedLauncherSource = Join-Path $TmpDir "$ArchivePrefix\scripts\global-hook-launcher.py"
    $SessionLauncherSource = Join-Path $TmpDir "$ArchivePrefix\scripts\global-session-start-launcher.py"
    $PluginSource = Join-Path $TmpDir "$ArchivePrefix\packages\opencode-plugin\sybermem.ts"
    $CoreSource = Join-Path $TmpDir "$ArchivePrefix\packages\core"
    $CliSource = Join-Path $TmpDir "$ArchivePrefix\packages\cli"
$ManifestSource = Join-Path $TmpDir "$ArchivePrefix\scripts\managed-install.json"
$RemoverSource = Join-Path $TmpDir "$ArchivePrefix\scripts\safe-managed-remove.py"

    if (-not (Test-Path $SkillsSrc)) {
        throw "Skills not found in archive"
    }

    function Remove-ManagedDirectory {
        param([string]$Root, [string]$Target)
        & $ClaudePython $RemoverSource child --root $Root --name (Split-Path -Leaf $Target)
        if ($LASTEXITCODE -ne 0) { throw "Managed removal failed: $Target" }
    }

    foreach ($target in $Targets) {
        if (-not (Test-Path $target.Path)) {
            New-Item -ItemType Directory -Path $target.Path -Force | Out-Null
        }
        foreach ($retiredSkill in @("sybermem-phase-confirm", "sybermem-team-publish", "sybermem-team-summary", "sybermem-link")) {
            $retiredPath = Join-Path $target.Path $retiredSkill
            if (Test-Path $retiredPath) {
                Remove-ManagedDirectory -Root $target.Path -Target $retiredPath
            }
        }
        foreach ($skill in @("sybermem-init-project", "sybermem-record", "sybermem-summary", "sybermem-resume", "sybermem-digest", "sybermem-phase-analyze", "using-sybermem", "sybermem-update", "sybermem-search", "sybermem-theme-digest", "sybermem-habit", "sybermem-uninstall", "sybermem-install")) {
            $src = Join-Path $SkillsSrc $skill
            $dst = Join-Path $target.Path $skill
            if (Test-Path $src) {
                if (Test-Path $dst) {
                    Remove-ManagedDirectory -Root $target.Path -Target $dst
                }
                Copy-Item -Path $src -Destination $dst -Recurse -Force
                Write-Host "  [$($target.Label)] installed: /$skill"
            }
        }
    }

    # Global launchers: only needed by the Claude Code lifecycle hooks.
        & $ClaudePython (Join-Path $ArchiveRoot "scripts\claude-runtime-deploy.py") --root $ArchiveRoot --home $env:USERPROFILE
    if ($LASTEXITCODE -ne 0) { throw "Claude runtime deployment refused" }

if (-not (Test-Path $CliDir)) {
        New-Item -ItemType Directory -Path $CliDir -Force | Out-Null
    }
    $pipExe = Join-Path $CliVenv "Scripts\pip.exe"
    & $ClaudePython -m venv $CliVenv
    if ($LASTEXITCODE -ne 0) { throw "SyberMem CLI runtime installation failed" }
    & (Join-Path $CliVenv "Scripts\python.exe") -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw "SyberMem CLI runtime installation failed" }
    & $pipExe install --upgrade --force-reinstall $CoreSource $CliSource
    if ($LASTEXITCODE -ne 0) { throw "SyberMem CLI runtime installation failed" }
    # Do NOT export SYBERMEM_HOME: it used to split the user-habit store away from the
    # documented ~/.sybermem home. The launcher only locates the venv now; Core
    # resolves the canonical home so launcher and bare `sybermem` share one store.
    @'
@echo off
"%USERPROFILE%\.claude\sybermem\cli\venv\Scripts\sybermem.exe" %*
'@ | Set-Content -Path $CliWrapper -Encoding ASCII
    & $ClaudePython (Join-Path $ArchiveRoot "scripts\_install_common.py") codex-hooks
    if ($LASTEXITCODE -ne 0) { throw "Codex hook installation failed" }
    Write-Host "  [Global] installed sybermem CLI: $CliWrapper"

    # Shared transactional OpenCode deployment.
    & $ClaudePython (Join-Path $ArchiveRoot "scripts\opencode-install.py") install --root $ArchiveRoot --home $env:USERPROFILE
    if ($LASTEXITCODE -ne 0) { throw "OpenCode deployment failed" }
    & $ClaudePython (Join-Path $ArchiveRoot "scripts\global-runtime.py") --root $ArchiveRoot --home $env:USERPROFILE
    if ($LASTEXITCODE -ne 0) { throw "Global runtime deployment failed" }
} finally {
    Remove-Item -Path $TmpDir -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host ""
Write-Host "=== Installation Complete ==="
Write-Host ""
Write-Host "Available Skills:"
Write-Host "  /sybermem-init-project  - Initialize or refresh SyberMem in the current project"
Write-Host "  /sybermem-record        - Create a record (auto-detects type)"
Write-Host "  /sybermem-summary       - Generate weekly/monthly reports"
Write-Host "  /sybermem-resume        - Build a read-only restart view for the current project"
Write-Host "  /sybermem-digest        - Create a durable phase digest from existing records"
Write-Host "  /sybermem-phase-analyze - Build or refresh the persistent phase index from project history"
Write-Host "  /using-sybermem         - Show current SyberMem status and the recommended next command"
Write-Host "  /sybermem-update        - Refresh global skills, then re-check the current project"
Write-Host "  /sybermem-search        - Search/query records by keyword, topic, phase range, date range, or record ID"
Write-Host "  /sybermem-theme-digest  - Create a durable topic-level digest"

Write-Host "  /sybermem-habit         - Manage user-level habit memory and reminders"
Write-Host "  /sybermem-uninstall     - Safely choose project-level or global uninstall"
Write-Host "  /sybermem-install       - Install the complete SyberMem system from a fresh machine (new-user entrypoint)"
Write-Host ""
# Honest PATH guidance: the wrapper lives in $CliDir, not on PATH by default on
# Windows. We do NOT modify persistent PATH automatically; detect and guide.
$sybermemOnPath = ($env:PATH -split ';' | Where-Object { $_.TrimEnd('\') -ieq $CliDir.TrimEnd('\') }).Count -gt 0
if ($sybermemOnPath) {
    Write-Host "sybermem CLI is installed and on PATH. You can now run: sybermem project init --register"
} else {
    Write-Host "sybermem CLI is installed at: $CliWrapper"
    Write-Host "To run it as ``sybermem`` from anywhere, add this directory to your PATH:"
    Write-Host "  $CliDir"
    Write-Host "  e.g. setx PATH `"$CliDir;`$env:PATH`"  (opens a new shell to take effect)"
    Write-Host "Or run it by full path: & `"$CliWrapper`" project init --register"
}
Write-Host ""
Write-Host "Next: open your project and run /sybermem-update"
Write-Host "If you only want the local project refresh check, run /sybermem-init-project"
Write-Host ""
Write-Host "Global Claude hook runtime deployed; project settings NOT migrated. Run sybermem project refresh once for new or legacy checkouts. Migrated projects follow global hook updates. Host behavior is unverified."
