param([string]$LogPath = (Join-Path $env:TEMP "warband-compile-review.log"))

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$infoPath = Join-Path $root "source\module_info.py"
$outputPattern = '(?m)^\s*export_dir\s*=\s*"([^"]+)"'
$outputMatch = [regex]::Match((Get-Content -LiteralPath $infoPath -Raw), $outputPattern)
if (-not $outputMatch.Success) { Write-Error "Cannot read export_dir from source/module_info.py"; exit 2 }
$outputDir = $outputMatch.Groups[1].Value.Replace('/', '\').TrimEnd('\')

$before = @{}
if (Test-Path -LiteralPath $outputDir) {
    Get-ChildItem -LiteralPath $outputDir -File -Filter "*.txt" | ForEach-Object { $before[$_.Name] = $_.LastWriteTimeUtc.Ticks }
}

# compile.bat pauses at completion. Redirecting cmd's stdin from NUL releases
# that pause while preserving the batch file's real exit code and full output.
$psi = [Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $env:ComSpec
$psi.Arguments = '/d /c compile.bat < nul'
$psi.WorkingDirectory = $root
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$process = [Diagnostics.Process]::new()
$process.StartInfo = $psi
[void]$process.Start()
$stdoutTask = $process.StandardOutput.ReadToEndAsync()
$stderrTask = $process.StandardError.ReadToEndAsync()
$process.WaitForExit()
$log = $stdoutTask.Result + $stderrTask.Result
Set-Content -LiteralPath $LogPath -Value $log -Encoding UTF8
Write-Host "Compile log: $LogPath"
Write-Host $log

$markers = @("Loading module... DONE.", "Loading plugins... DONE.", "Checking module syntax... DONE.", "Allocating identifiers... DONE.", "Compiling module... DONE.", "Exporting module... DONE.", "COMPILATION SUCCESSFUL.", "Patched")
$missing = @($markers | Where-Object { $log -notmatch [regex]::Escape($_) })
$updated = @()
if (Test-Path -LiteralPath $outputDir) {
    $updated = @(Get-ChildItem -LiteralPath $outputDir -File -Filter "*.txt" | Where-Object { -not $before.ContainsKey($_.Name) -or $before[$_.Name] -ne $_.LastWriteTimeUtc.Ticks })
}

if ($process.ExitCode -ne 0 -or $missing.Count -gt 0) {
    Write-Host "BUILD REVIEW: FAILED (exit $($process.ExitCode))"
    if ($missing.Count) { Write-Host "Missing output markers: $($missing -join ', ')" }
    exit 1
}
if (-not (Test-Path -LiteralPath $outputDir) -or $updated.Count -eq 0) {
    Write-Host "BUILD REVIEW: COMPILE PASSED, EXPORT NOT VERIFIED ($outputDir)"
    exit 1
}
Write-Host "BUILD REVIEW: PASSED (exit 0; $($updated.Count) exported .txt files updated)"
Write-Host "Export directory: $outputDir"
exit 0
