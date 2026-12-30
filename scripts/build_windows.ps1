$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot\.."
function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed ($LASTEXITCODE)" }
}
$compiler = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (!(Test-Path $compiler)) { $compiler = (Get-Command ISCC.exe).Source }
Invoke-Checked python @('-m','PyInstaller','--noconfirm','--clean','--windowed','--onedir',
    '--name','Vasya AI','--distpath','build/packaging/dist','--workpath','build/packaging/work',
    '--specpath','build/packaging/spec','--collect-all','wasmtime','--exclude-module','faster_whisper','--collect-data','dateparser',
    '--add-data',"$PWD\assets;assets",'main.py')
$binary = "$PWD\build\packaging\dist\Vasya AI\Vasya AI.exe"
function Set-ReleaseSignature([string]$Path) {
    if (!$env:VASYA_SIGN_THUMBPRINT) { return }
    $cert = Get-Item "Cert:\CurrentUser\My\$env:VASYA_SIGN_THUMBPRINT"
    $result = Set-AuthenticodeSignature -FilePath $Path -Certificate $cert -HashAlgorithm SHA256 -TimestampServer 'http://timestamp.digicert.com'
    if ($result.Status -ne 'Valid') { throw "Signature verification failed for $Path" }
}
Invoke-Checked python @('scripts/check_desktop_payload.py','build/packaging/dist/Vasya AI')
Set-ReleaseSignature $binary
Invoke-Checked $compiler @('packaging\windows.iss')
Set-ReleaseSignature "$PWD\build\packaging\release\Vasya-Setup-x64.exe"
