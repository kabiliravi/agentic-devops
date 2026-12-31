# SPDX-License-Identifier: GPL-3.0-only
# Open the skills catalog by default. Git shortcuts are opt-in.
[CmdletBinding(DefaultParameterSetName='Catalog')]
param(
    [Parameter(ParameterSetName='Catalog')][switch]$Catalog,
    [Parameter(ParameterSetName='Local')][switch]$Git,
    [Parameter(ParameterSetName='Target')][switch]$SelectTarget
)
if (-not ($Git -or $SelectTarget)) {
    & python -B "$PSScriptRoot/.agents/skills/common/catalog.py"
} elseif ($SelectTarget) {
    & python -B "$PSScriptRoot/.agents/skills/cicd/github/scripts/cli.py"
} else {
    & python -B "$PSScriptRoot/.agents/skills/cicd/github/scripts/cli.py" --on-target
}
exit $LASTEXITCODE
