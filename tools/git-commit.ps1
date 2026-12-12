param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $GitArguments
)

$repoRoot = Split-Path -Parent $PSScriptRoot
$hookPath = Join-Path $repoRoot 'hooks'
& git -c "core.hooksPath=$hookPath" @GitArguments
exit $LASTEXITCODE
