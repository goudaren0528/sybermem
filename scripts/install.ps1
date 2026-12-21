# SyberMem - install script (Windows)
# Copy skills to the Claude Code, OpenCode, and Codex user directories.

$ErrorActionPreference = "Stop"
$AdrPath = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$SkillSource = Join-Path $AdrPath "packages\claude-skills"
$LauncherDir = Join-Path $env:USERPROFILE ".claude\sybermem"
$LauncherPath = Join-Path $LauncherDir "launch_record_change_on_stop.py"
$UnifiedLauncherSource = Join-Path $AdrPath "scripts\global-hook-launcher.py"
$UnifiedLauncherPath = Join-Path $LauncherDir "launch_hook.py"
# Probe candidates before any install side effects; a PATH python.cmd can be a
# broken shim despite Get-Command finding it. Only a real .exe is accepted.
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
$LauncherSource = Join-Path $AdrPath "scripts\global-stop-hook-launcher.py"
$SessionLauncherSource = Join-Path $AdrPath "scripts\global-session-start-launcher.py"
$SessionLauncherPath = Join-Path $LauncherDir "launch_session_start_context.py"
$ManifestSource = Join-Path $AdrPath "scripts\managed-install.json"
$ManifestPath = Join-Path $LauncherDir "managed-install.json"
$RemoverSource = Join-Path $AdrPath "scripts\safe-managed-remove.py"
$RemoverPath = Join-Path $LauncherDir "safe-managed-remove.py"
$CliDir = Join-Path $env:USERPROFILE ".claude\sybermem\cli"
$CliVenv = Join-Path $CliDir "venv"
$CliWrapper = Join-Path $CliDir "sybermem.cmd"
$PluginSource = Join-Path $AdrPath "packages\opencode-plugin\sybermem.ts"
$OpenCodePluginDir = Join-Path $env:USERPROFILE ".config\opencode\plugins"
$LegacyLocalSkills = Join-Path $AdrPath ".claude\skills"

$Targets = @(
    @{ Path = Join-Path $env:USERPROFILE ".claude\skills"; Label = "Claude Code" }
    @{ Path = Join-Path $env:USERPROFILE ".config\opencode\skills"; Label = "OpenCode" }
    @{ Path = Join-Path $env:USERPROFILE ".agents\skills"; Label = "Codex" }
)

Write-Host "=== SyberMem Install ==="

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
        $src = Join-Path $SkillSource $skill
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
    & $ClaudePython (Join-Path $AdrPath "scripts\claude-runtime-deploy.py") --root $AdrPath --home $env:USERPROFILE
    if ($LASTEXITCODE -ne 0) { throw "Claude runtime deployment refused" }

# sybermem CLI/runtime: install unconditionally. OpenCode skills (search/record/
# using-sybermem) call the `sybermem` CLI, so gating this on ~/.claude would leave
# OpenCode-only machines with skills that invoke a runtime that was never installed.
if (-not (Test-Path $CliDir)) {
    New-Item -ItemType Directory -Path $CliDir -Force | Out-Null
}
& $ClaudePython -m venv $CliVenv
if ($LASTEXITCODE -ne 0) { throw "SyberMem CLI runtime installation failed" }
& (Join-Path $CliVenv "Scripts\python.exe") -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "SyberMem CLI runtime installation failed" }
& (Join-Path $CliVenv "Scripts\pip.exe") install --upgrade --force-reinstall (Join-Path $AdrPath "packages\core") (Join-Path $AdrPath "packages\cli")
if ($LASTEXITCODE -ne 0) { throw "SyberMem CLI runtime installation failed" }
# Do NOT export SYBERMEM_HOME: it used to split the user-habit store away from the
# documented ~/.sybermem home. The launcher only locates the venv now; Core resolves
# the canonical home so launcher and bare `sybermem` share one habit store.
@'
@echo off
"%USERPROFILE%\.claude\sybermem\cli\venv\Scripts\sybermem.exe" %*
'@ | Set-Content -Path $CliWrapper -Encoding ASCII
& $ClaudePython (Join-Path $AdrPath "scripts\_install_common.py") codex-hooks
if ($LASTEXITCODE -ne 0) { throw "Codex hook installation failed" }
Write-Host "  [Global] installed sybermem CLI: $CliWrapper"




    # Shared transactional OpenCode deployment.
    & $ClaudePython (Join-Path $AdrPath "scripts\opencode-install.py") install --root $AdrPath --home $env:USERPROFILE
    if ($LASTEXITCODE -ne 0) { throw "OpenCode deployment failed" }
    & $ClaudePython (Join-Path $AdrPath "scripts\global-runtime.py") --root $AdrPath --home $env:USERPROFILE
    if ($LASTEXITCODE -ne 0) { throw "Global runtime deployment failed" }

Write-Host ""
Write-Host "=== Install Complete ==="
Write-Host ""
Write-Host "Available Skills:"
Write-Host "  /sybermem-init-project  - Initialize or refresh the current project"
Write-Host "  /sybermem-record        - Create a record (auto-detects type)"
Write-Host "  /sybermem-summary       - Generate weekly/monthly reports"
Write-Host "  /sybermem-resume        - Build a read-only restart view"
Write-Host "  /sybermem-digest        - Create a durable phase digest"
Write-Host "  /sybermem-phase-analyze - Build or refresh the phase index"
Write-Host "  /using-sybermem         - Show status and the recommended next command"
Write-Host "  /sybermem-update        - Refresh global skills and the current project"
Write-Host "  /sybermem-search        - Search records by query, topic, phase, date, or ID"
Write-Host "  /sybermem-theme-digest  - Create a cross-phase topic digest"

Write-Host "  /sybermem-habit         - Manage user-level habit memory and reminders"
Write-Host "  /sybermem-uninstall     - Safely choose project-level or global uninstall"
Write-Host "  /sybermem-install       - Install the complete SyberMem system from a fresh machine (new-user entrypoint)"
Write-Host ""
# Honest PATH guidance: the wrapper lives in $CliDir, which is not on PATH by
# default on Windows. We do NOT modify the user's persistent PATH automatically
# (that is a visible, persistent change); we detect and guide instead.
$sybermemOnPath = ($env:PATH -split ';' | Where-Object { $_.TrimEnd('\') -ieq $CliDir.TrimEnd('\') }).Count -gt 0
if ($sybermemOnPath) {
    Write-Host "sybermem CLI installed and on PATH. Run: sybermem project init --register"
} else {
    Write-Host "sybermem CLI installed at: $CliWrapper"
    Write-Host "To run it as ``sybermem`` from anywhere, add this directory to your PATH:"
    Write-Host "  $CliDir"
    Write-Host "  e.g. setx PATH `"$CliDir;`$env:PATH`"  (opens a new shell to take effect)"
    Write-Host "Or run it by full path: & `"$CliWrapper`" project init --register"
}
Write-Host ""
Write-Host "Next: open your project and run /sybermem-update"
Write-Host "For initialization only, run /sybermem-init-project"
Write-Host ""
Write-Host "Global Claude hook runtime deployed; project settings NOT migrated. Run sybermem project refresh once for new or legacy checkouts. Migrated projects follow global hook updates. Host behavior is unverified."

if ((Test-Path (Join-Path $LegacyLocalSkills "sybermem-init-project")) -or
    (Test-Path (Join-Path $LegacyLocalSkills "sybermem-record")) -or
    (Test-Path (Join-Path $LegacyLocalSkills "sybermem-summary")) -or
    (Test-Path (Join-Path $LegacyLocalSkills "sybermem-update"))) {
    Write-Host ""
    Write-Host "Migration note: this repository still has old project-level SyberMem skill copies (.claude/skills/sybermem-*)."
    Write-Host "They may appear alongside global skills; delete them after switching to global installation."
}
