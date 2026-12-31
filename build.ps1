# Build the ruined church: tables, assembly, tests, tape and GIFs.
# Usage: powershell -ExecutionPolicy Bypass -File build.ps1 [-Run] [-Crossings 3]
# -Run opens the tape in Speccy. Crossings is how many the tests watch.
param([switch]$Run, [int]$Crossings = 3)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$python = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"  # NumPy, SkoolKit
$imagePython = 'C:\Python314\python.exe'                            # Pillow
$speccy = 'C:\Users\Jeff\Desktop\Coding-Projects\Speccy'
$assembler = "$speccy\sjasm\sjasmplus.exe"

function Invoke-Step($name, $program, $arguments) {
    Write-Host "== $name"
    & $program @arguments
    if ($LASTEXITCODE -ne 0) { throw "$name failed" }
}

# Assemble src/<name>.asm. Any warning stops the build too.
function Invoke-Assembler($name) {
    Write-Host "== Assemble $name"
    $ErrorActionPreference = 'Continue'     # it reports on stderr
    $said = & $assembler --nologo --msg=war --inc=src/gen `
        "--sym=builds/$name.sym" "--lst=builds/$name.lst" "src/$name.asm" 2>&1
    $code = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($code -ne 0 -or $said) { $said | Out-Host; throw "$name failed" }
}

# Start a program without waiting for it; its output goes to a file.
function Start-Check($name, $program, $arguments) {
    $job = Start-Process $program $arguments -NoNewWindow -PassThru `
        -RedirectStandardOutput "builds/$name.txt" `
        -RedirectStandardError "builds/$name.err"
    $null = $job.Handle                     # needed to read ExitCode later
    @{ Name = $name; Job = $job }
}

# Wait for all of them, show what they said, and stop on failure.
function Wait-Checks($jobs) {
    $failed = @()
    foreach ($entry in $jobs) {
        $entry.Job.WaitForExit()
        Get-Content "builds/$($entry.Name).txt" | Out-Host
        if ($entry.Job.ExitCode -ne 0) {
            Get-Content "builds/$($entry.Name).err" | Out-Host
            $failed += $entry.Name
        }
    }
    if ($failed) { throw "Failed: $failed" }
}

New-Item -ItemType Directory -Force builds, src\gen | Out-Null
if (-not (Test-Path reference\ruin_final.raw)) {
    Invoke-Step 'Mock-up' $python @('reference/ruin_final.py')
}
Invoke-Step 'Tables' $python @('tools/church/make_church_tables.py', 'src/gen')
Invoke-Assembler 'ruined_church'
Invoke-Assembler 'beam_test'
Invoke-Step 'Tape' '.\bin2tap.exe' @('-a', '24576', '-r', '32768',
    '-c', '24575', '-b', '-n', 'church', '-o', 'builds/ruined-church.tap',
    'builds/ruined-church.bin')

# Each crossing is watched by a process of its own, with both timings.
Write-Host "== Test the model, the recorder, $Crossings crossings and the tape"
$period = [int](Select-String 'PERIOD +EQU (\d+)' src\gen\config.asm).Matches[0].Groups[1].Value
$program = 'builds/ruined-church.bin', 'builds/ruined_church.sym'
$jobs = @(
    Start-Check 'test_model' $python @('tools/church/test_model.py',
        'reference/ruin_final.raw', 'builds/mock_up.raw')
    Start-Check 'test_beam' $python @('tools/harness/test_beam.py',
        'builds/beam_test.bin', 'builds/beam_test.sym')
    Start-Check 'test_tape' $python (@('tools/harness/test_tape.py') +
        $program + 'builds/ruined-church.tap'))
foreach ($mode in 'real', 'speccy') {
    foreach ($number in 0..($Crossings - 1)) {
        $arguments = @('tools/harness/test_church.py') + $program +
            @("$($number * $period)", "$period", $mode)
        if ($mode -eq 'real' -and $number -eq 0) {
            $arguments += 'builds/church.raw'
        }
        $jobs += Start-Check "test_${mode}_$number" $python $arguments
    }
}
Wait-Checks $jobs

Write-Host '== Pictures'
$jobs = @(
    Start-Check 'gif' $imagePython @('tools/harness/images.py', 'film',
        'builds/ruined-church.gif', 'builds/church.raw')
    Start-Check 'compare' $imagePython @('tools/harness/images.py', 'compare',
        'builds/compare.gif', 'builds/compare.png',
        'Mock-up', 'builds/mock_up.raw', 'Z80', 'builds/church.raw'))
Wait-Checks $jobs
Write-Host 'Built builds/ruined-church.tap'
if ($Run) { & "$speccy\Speccy.exe" -48 -fasttap "$PSScriptRoot\builds\ruined-church.tap" }
