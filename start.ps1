# SPDX-License-Identifier: GPL-3.0-only
# Start Git on this computer, choose an SSH target, or open the full skills catalog.
[CmdletBinding(DefaultParameterSetName='Local')]
param(
    [Parameter(ParameterSetName='Catalog')][switch]$Catalog,
    [Parameter(ParameterSetName='Target')][switch]$SelectTarget
)
if ($Catalog) {
    & python -B "$PSScriptRoot/.agents/skills/common/catalog.py"
} elseif ($SelectTarget) {
    & python -B "$PSScriptRoot/.agents/skills/cicd/github/scripts/cli.py"
} else {
    & python -B "$PSScriptRoot/.agents/skills/cicd/github/scripts/cli.py" --on-target
}
exit $LASTEXITCODE
