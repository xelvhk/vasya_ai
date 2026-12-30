# Disposable CI runner only. Avoid touching a real installation.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true') { throw 'Requires a disposable GitHub runner' }
$dir = Join-Path $env:RUNNER_TEMP 'Vasya smoke'
$env:VASYA_APP_DATA_DIR = Join-Path $env:RUNNER_TEMP 'Vasya test data'
$env:VASYA_VERIFY_STT_RUNTIME = '1'
$env:VOICE_RUNTIME_PREWARM_ENABLED = 'false'
$env:MORNING_SHOW_PREWARM_ENABLED = 'false'
$installer = "$PWD\build\packaging\release\Vasya-Setup-x64.exe"
function Invoke-Installer($file, $options) {
    $result = Start-Process $file -ArgumentList $options -Wait -PassThru
    if ($result.ExitCode -ne 0) { throw "Install/uninstall failed: $($result.ExitCode)" }
}
$flags = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=`"$dir`""
Invoke-Installer $installer $flags
$process = Start-Process "$dir\Vasya AI.exe" -WorkingDirectory $dir -PassThru
try {
    Start-Sleep -Seconds 20
    if ($process.HasExited) { throw 'Vasya exited early' }
    $profileFile = "$env:VASYA_APP_DATA_DIR\config\.env"
    $original = (Get-FileHash $profileFile).Hash
    if (!(Test-Path "$env:VASYA_APP_DATA_DIR\data\avatar_widget.json")) { throw 'Widget failed to start' }
} finally {
    if (!$process.HasExited) { Stop-Process -Id $process.Id -Force; $process.WaitForExit() }
}
Invoke-Installer $installer $flags
Invoke-Installer "$dir\unins000.exe" '/VERYSILENT /NORESTART'
if ((Test-Path "$dir\Vasya AI.exe") -or (Get-FileHash $profileFile).Hash -ne $original) {
    throw 'Removal or profile preservation failed'
}
