# Film the choices of damage to the stone, from the Python model.
# Usage: powershell -ExecutionPolicy Bypass -File mock_ups.ps1
# It writes builds/ruin.gif and ruin.png. The demo itself does not change.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"  # NumPy
$imagePython = 'C:\Python314\python.exe'                            # Pillow
New-Item -ItemType Directory -Force builds | Out-Null

# Run commands side by side and stop if one of them fails.
function Wait-All($jobs) {
    foreach ($job in $jobs) { $job.WaitForExit() }
    if ($jobs | Where-Object { $_.ExitCode -ne 0 }) { throw 'A mock-up failed' }
}
function Start-One($program, $arguments) {
    $job = Start-Process $program $arguments -NoNewWindow -PassThru
    $null = $job.Handle                 # needed to read ExitCode later
    $job
}

$jobs = foreach ($ruin in 'none', 'cracked', 'broken') {
    $env:CHURCH_RUIN = $ruin
    Start-One $python "tools/church/film.py builds/ruin_$ruin.raw 2"
}
$env:CHURCH_RUIN = $null
Wait-All $jobs
$films = '"As it is" builds/ruin_none.raw Cracked builds/ruin_cracked.raw ' +
    'Broken builds/ruin_broken.raw'
Wait-All @(
    Start-One $imagePython "tools/harness/images.py choices builds/ruin.gif builds/ruin.png 3 $films")
Write-Host 'Made builds/ruin.gif'
