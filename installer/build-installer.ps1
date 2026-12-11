param(
  [Parameter(Mandatory=$true)][string]$Payload,
  [Parameter(Mandatory=$true)][string]$MakeNsis,
  [Parameter(Mandatory=$true)][string]$WebView2Bootstrapper,
  [Parameter(Mandatory=$true)][string]$BuildDirectory,
  [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$payloadRoot = (Resolve-Path -LiteralPath $Payload).Path
$compiler = (Resolve-Path -LiteralPath $MakeNsis).Path
$webview = (Resolve-Path -LiteralPath $WebView2Bootstrapper).Path
$signature = Get-AuthenticodeSignature -LiteralPath $webview
if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'CN=Microsoft Corporation') { throw 'Expected a valid Microsoft-signed WebView2 bootstrapper.' }
if (Test-Path -LiteralPath $BuildDirectory) { throw 'Choose a new build directory.' }
$build = (New-Item -ItemType Directory -Path $BuildDirectory).FullName
Copy-Item -LiteralPath $payloadRoot -Destination (Join-Path $build 'payload') -Recurse
Copy-Item -LiteralPath $webview -Destination (Join-Path $build 'MicrosoftEdgeWebview2Setup.exe')
foreach ($name in @('Muhawwil.nsi', 'generate-payload.py', 'SetupWindow.cs', 'package-setup.py')) {
  Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $build
}
$sourceLauncher = Join-Path (Split-Path -Parent $PSScriptRoot) 'launcher\MuhawwilLauncher.cs'
if (!(Test-Path -LiteralPath $sourceLauncher)) {
  $sourceLauncher = Join-Path $PSScriptRoot 'MuhawwilLauncher.cs'
}
$csc=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$root = Join-Path $build 'payload'
& $csc /nologo /target:winexe /platform:anycpu /optimize+ /codepage:65001 /reference:System.Windows.Forms.dll "/win32icon:$root\public\Muhawwil.ico" "/out:$root\Muhawwil.exe" $sourceLauncher
if ($LASTEXITCODE -ne 0) { throw 'Launcher build failed.' }
$owned=Get-ChildItem -LiteralPath $root -File -Force -Recurse
$paths=@($owned | ForEach-Object { $_.FullName.Substring($root.Length+1) })
if ($paths -match '(^|\\)(\.runtime|__pycache__|\.git|\.env|preferences\.json|history\.sqlite3.*|desktop-session\.json)(\\|$)|["$]') { throw 'Invalid or private path found in payload.' }
$lines=@($paths | Sort-Object | ForEach-Object { 'Delete "$INSTDIR\'+$_+'"' })
$lines+=@(Get-ChildItem -LiteralPath $root -Directory -Recurse -Force | Sort-Object {$_.FullName.Length} -Descending | ForEach-Object { 'RMDir "$INSTDIR\'+$_.FullName.Substring($root.Length+1)+'"' })
[IO.File]::WriteAllLines((Join-Path $build 'uninstall-files.nsh'),[string[]]$lines,[Text.UTF8Encoding]::new($true))
Push-Location -LiteralPath $build
try {
  & $Python generate-payload.py
  if ($LASTEXITCODE -ne 0) { throw 'Payload list generation failed.' }
  & $compiler /INPUTCHARSET UTF8 /V3 /DOUTPUT=Muhawwil-Backend.exe Muhawwil.nsi
  if ($LASTEXITCODE -ne 0) { throw 'Installer build failed.' }
  & $csc /nologo /target:winexe /platform:anycpu /optimize+ /codepage:65001 /reference:System.Windows.Forms.dll /reference:System.Drawing.dll "/win32icon:$root\public\Muhawwil.ico" "/resource:$root\public\brand\muhawwil-menu-dark.png,Brand.png" /out:SetupBranded.exe SetupWindow.cs
  if ($LASTEXITCODE -ne 0) { throw 'Installer window build failed.' }
  & $Python package-setup.py (Join-Path $build 'Muhawwil-1.0.0-Setup-x64.exe')
  if ($LASTEXITCODE -ne 0) { throw 'Installer packaging failed.' }
} finally { Pop-Location }
