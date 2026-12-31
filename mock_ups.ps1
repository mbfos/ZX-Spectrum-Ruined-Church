# Film the choices of glass and of damage to the stone, from the Python model.
# Usage: powershell -ExecutionPolicy Bypass -File mock_ups.ps1
# It writes builds/glass.gif, glass.png, ruin.gif and ruin.png. The demo
# itself does not change.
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

$jobs = foreach ($glass in 'current', 'roses', 'saints', 'patterns') {
    $env:CHURCH_GLASS = $glass
    Start-One $python "tools/church/film.py builds/glass_$glass.raw 2"
}
$env:CHURCH_GLASS = $null
$jobs += foreach ($ruin in 'cracked', 'broken') {
    $env:CHURCH_RUIN = $ruin
    Start-One $python "tools/church/film.py builds/ruin_$ruin.raw 2"
}
$env:CHURCH_RUIN = $null
Wait-All $jobs
$glass = 'Current builds/glass_current.raw Roses builds/glass_roses.raw ' +
    'Saints builds/glass_saints.raw Patterns builds/glass_patterns.raw'
$ruin = '"As it is" builds/glass_current.raw Cracked builds/ruin_cracked.raw ' +
    'Broken builds/ruin_broken.raw'
Wait-All @(
    Start-One $imagePython "tools/harness/images.py choices builds/glass.gif builds/glass.png 2 $glass"
    Start-One $imagePython "tools/harness/images.py choices builds/ruin.gif builds/ruin.png 3 $ruin")
Write-Host 'Made builds/glass.gif and builds/ruin.gif'
