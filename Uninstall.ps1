[CmdletBinding()]
param()
# Removes the agent skill copies and this folder from the user PATH. Projects and this checkout are left alone.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
foreach ($t in @((Join-Path $env:USERPROFILE '.claude\skills\wallpaper-forge'), (Join-Path $env:USERPROFILE '.agents\skills\wallpaper-forge'))) {
  if (Test-Path $t) { Remove-Item -Recurse -Force $t; Write-Host "removed $t" }
}
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
$parts = $userPath -split ';' | Where-Object { $_ -and ($_.TrimEnd('\') -ne $root.TrimEnd('\')) }
[Environment]::SetEnvironmentVariable('Path', ($parts -join ';'), 'User')
Write-Host 'done. A bundle shim (if any) is removed by: python <bundle>\TOOLS\app_paths.py --fix --prune-dead'
