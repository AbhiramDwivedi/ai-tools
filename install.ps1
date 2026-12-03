# Install every standalone skill in .\skills into Claude Code, Codex, and Antigravity,
# and every plugin in .\plugins into Antigravity.
# Claude Code and Codex use directory junctions by default (pass -Copy to copy instead).
# Antigravity (~/.gemini/config/) always receives real copies because its runtime skips junctions.
param([switch]$Copy)
$ErrorActionPreference = 'Stop'

function Install-ItemLink {
    param(
        [string]$Source,
        [string]$Dest,
        [switch]$ForceCopy
    )
    $existing = Get-Item -LiteralPath $Dest -Force -ErrorAction SilentlyContinue
    if ($existing) {
        # A junction must be removed on its own: Remove-Item -Recurse on a junction in
        # Windows PowerShell 5.1 can delete the files in the repo it points to.
        if ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint) { [IO.Directory]::Delete($Dest) }
        else { Remove-Item -LiteralPath $Dest -Recurse -Force }
    }
    if ($Copy -or $ForceCopy) { Copy-Item -Recurse $Source $Dest }
    else { New-Item -ItemType Junction -Path $Dest -Target $Source | Out-Null }
    Write-Output "installed $(Split-Path -Leaf $Dest) -> $Dest"
}

$codexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$linkSkillTargets = @(
    (Join-Path $HOME '.claude\skills'),
    (Join-Path $codexHome 'skills')
)
$agySkills = Join-Path $HOME '.gemini\config\skills'

foreach ($target in $linkSkillTargets) {
    New-Item -ItemType Directory -Force -Path $target | Out-Null
    foreach ($skill in Get-ChildItem -Directory (Join-Path $PSScriptRoot 'skills')) {
        Install-ItemLink -Source $skill.FullName -Dest (Join-Path $target $skill.Name)
    }
}

New-Item -ItemType Directory -Force -Path $agySkills | Out-Null
foreach ($skill in Get-ChildItem -Directory (Join-Path $PSScriptRoot 'skills')) {
    Install-ItemLink -Source $skill.FullName -Dest (Join-Path $agySkills $skill.Name) -ForceCopy
}

$pluginsRoot = Join-Path $PSScriptRoot 'plugins'
if (Test-Path -LiteralPath $pluginsRoot) {
    $agyPlugins = Join-Path $HOME '.gemini\config\plugins'
    New-Item -ItemType Directory -Force -Path $agyPlugins | Out-Null
    foreach ($plugin in Get-ChildItem -Directory $pluginsRoot) {
        Install-ItemLink -Source $plugin.FullName -Dest (Join-Path $agyPlugins $plugin.Name) -ForceCopy
    }
}
