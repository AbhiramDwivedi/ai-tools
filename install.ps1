# Install every skill in .\skills into Claude Code, Codex, and Antigravity,
# and every plugin in .\plugins into Antigravity (plus plugin skills for Claude Code and Codex).
# Uses directory junctions, so edits in this repo go live. Pass -Copy to copy instead.
param([switch]$Copy)
$ErrorActionPreference = 'Stop'

function Install-ItemLink {
    param([string]$Source, [string]$Dest)
    $existing = Get-Item -LiteralPath $Dest -Force -ErrorAction SilentlyContinue
    if ($existing) {
        # A junction must be removed on its own: Remove-Item -Recurse on a junction in
        # Windows PowerShell 5.1 can delete the files in the repo it points to.
        if ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint) { [IO.Directory]::Delete($Dest) }
        else { Remove-Item -LiteralPath $Dest -Recurse -Force }
    }
    if ($Copy) { Copy-Item -Recurse $Source $Dest }
    else { New-Item -ItemType Junction -Path $Dest -Target $Source | Out-Null }
    Write-Output "installed $(Split-Path -Leaf $Dest) -> $Dest"
}

$codexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$skillTargets = @(
    (Join-Path $HOME '.claude\skills'),
    (Join-Path $codexHome 'skills'),
    (Join-Path $HOME '.gemini\config\skills')
)

foreach ($target in $skillTargets) {
    New-Item -ItemType Directory -Force -Path $target | Out-Null
    foreach ($skill in Get-ChildItem -Directory (Join-Path $PSScriptRoot 'skills')) {
        Install-ItemLink -Source $skill.FullName -Dest (Join-Path $target $skill.Name)
    }
}

$pluginsRoot = Join-Path $PSScriptRoot 'plugins'
if (Test-Path -LiteralPath $pluginsRoot) {
    $agyPlugins = Join-Path $HOME '.gemini\config\plugins'
    New-Item -ItemType Directory -Force -Path $agyPlugins | Out-Null
    foreach ($plugin in Get-ChildItem -Directory $pluginsRoot) {
        Install-ItemLink -Source $plugin.FullName -Dest (Join-Path $agyPlugins $plugin.Name)
        $pluginSkills = Join-Path $plugin.FullName 'skills'
        if (Test-Path -LiteralPath $pluginSkills) {
            foreach ($target in @((Join-Path $HOME '.claude\skills'), (Join-Path $codexHome 'skills'))) {
                New-Item -ItemType Directory -Force -Path $target | Out-Null
                foreach ($pskill in Get-ChildItem -Directory $pluginSkills) {
                    Install-ItemLink -Source $pskill.FullName -Dest (Join-Path $target $pskill.Name)
                }
            }
        }
    }
}
