$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
tar -xzf setup.tgz
$arch = if ($env:ARCH -eq 'amd64') {'x64'} else {'arm64'}
$title = 'AIO CRW'
$upgrade = '16D62DC0-BC14-4925-B010-18EF0B08E7CA'
$component = 'F499A1C3-077C-4E38-8046-949E04245BA3'
$version = $env:VERSION
if ($version.Contains('-nightly.')) {
  $title += ' - Nightly'
  $upgrade = 'ECC93BEC-5114-4225-B7DA-4427E84D6829'
  $component = '3664FC45-4D88-4BE6-83C1-5380A964C915'
  $version = Get-Date -AsUTC -Format 'yy.M.ddHH'
}
dotnet tool install --tool-path .tools wix --version 6.0.2
New-Item -ItemType Directory out
$msi = Join-Path $PWD "out/aio-crw-$env:VERSION-$env:ARCH.msi"
.tools/wix.exe build release/Installer.wxs -arch $arch -bindpath "staged=$PWD\setup" -d "Component=$component" -d "Title=$title" -d "Upgrade=$upgrade" -d "Version=$version" -o $msi
$test = Start-Process msiexec.exe -ArgumentList "/i $msi /qn /norestart" -Wait -PassThru
if ($test.ExitCode -ne 0) { throw "MSI failed with $($test.ExitCode)" }
if (!(Test-Path "$env:ProgramFiles/$title/setup.cjs")) { throw "Missing setup" }

# Render and exercise the actual native controls without registering any clients.
powershell.exe -NoProfile -ExecutionPolicy Bypass -STA -File release/Setup.ps1 -Snapshot "$PWD/out/windows-$env:ARCH.png"
if ($LASTEXITCODE -ne 0) { throw 'Windows setup UI verification failed' }

# A working form alone does not prove WiX included the nested setup files.
$root = Join-Path $env:ProgramFiles $title
Get-ChildItem setup -Recurse -File -Force | ForEach-Object {
    $relative = [IO.Path]::GetRelativePath("$PWD/setup", $_.FullName)
    $installed = Join-Path $root $relative
    if ((Get-FileHash -LiteralPath $installed).Hash -ne (Get-FileHash -LiteralPath $_.FullName).Hash) {
        throw "Installed file differs: $relative"
    }
}
node "$root/setup.cjs" --app=1 --no-marketplace --endpoint=https://crw.example.com
$remove = Start-Process msiexec.exe -ArgumentList "/x $msi /qn /norestart" -Wait -PassThru
if ($remove.ExitCode -or (Test-Path "$root/setup.cjs")) { throw 'MSI uninstall failed' }
