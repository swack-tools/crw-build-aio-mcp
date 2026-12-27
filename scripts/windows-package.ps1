$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
tar -xzf setup.tgz
$arch = if ($env:ARCH -eq 'amd64') {'x64'} else {'arm64'}
$title = 'AIO CRW'
$upgrade = '16D62DC0-BC14-4925-B010-18EF0B08E7CA'
$version = $env:VERSION
if ($version.Contains('-nightly.')) {
  $title += ' - Nightly'
  $upgrade = 'ECC93BEC-5114-4225-B7DA-4427E84D6829'
  $version = Get-Date -AsUTC -Format 'yy.M.ddHH'
}
dotnet tool install --tool-path .tools wix --version 6.0.2
New-Item -ItemType Directory out
$msi = "out/aio-crw-$env:VERSION-$env:ARCH.msi"
.tools/wix.exe build release/Installer.wxs -arch $arch -d "Title=$title" -d "Upgrade=$upgrade" -d "Version=$version" -o $msi
$test = Start-Process msiexec.exe -ArgumentList "/i $msi /qn /norestart" -Wait -PassThru
if ($test.ExitCode -ne 0) { throw "MSI failed with $($test.ExitCode)" }
if (!(Test-Path "$env:LOCALAPPDATA/$title/setup.cjs")) { throw "Missing setup" }
