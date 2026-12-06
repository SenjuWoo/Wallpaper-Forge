[CmdletBinding()]
param()
# Removes the agent skill copies and this folder from the user PATH. Projects and this checkout are left alone.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$skillDirs = @((Join-Path $env:USERPROFILE '.claude\skills\wallpaper-forge'), (Join-Path $env:USERPROFILE '.agents\skills\wallpaper-forge'))
# Mirror Install.ps1: Hermes skills folders (default + every profile that has one).
if ($env:LOCALAPPDATA) {
  $hsDefault = Join-Path $env:LOCALAPPDATA 'hermes\skills\wallpaper-forge'
  if (Test-Path (Split-Path $hsDefault -Parent)) { $skillDirs += $hsDefault }
  $profRoot = Join-Path $env:LOCALAPPDATA 'hermes\profiles'
  if (Test-Path $profRoot) {
    $skillDirs += Get-ChildItem $profRoot -Directory -ErrorAction SilentlyContinue |
      ForEach-Object { Join-Path $_.FullName 'skills\wallpaper-forge' } |
      Where-Object { Test-Path (Split-Path $_ -Parent) }
  }
}
foreach ($t in $skillDirs | Select-Object -Unique) {
  if (Test-Path $t) { Remove-Item -Recurse -Force $t; Write-Host "removed $t" }
}
# Read as stored (%VARS% not expanded), written back with the same registry type and only when this folder was listed.
$key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
$userPath = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
if ($userPath) {
  $parts = @($userPath -split ';' | Where-Object { $_ })
  $keep = @($parts | Where-Object { [Environment]::ExpandEnvironmentVariables($_).TrimEnd('\') -ine $root.TrimEnd('\') })
  if ($keep.Count -ne $parts.Count) {
    $key.SetValue('Path', ($keep -join ';'), $key.GetValueKind('Path'))
    [Environment]::SetEnvironmentVariable('WPFORGE_PATH_SIGNAL', $null, 'User')   # tells open programs the environment changed
    Write-Host "removed $root from the user PATH"
  }
}
$key.Close()
Write-Host 'done. A bundle shim (if any) is removed by: python <bundle>\TOOLS\app_paths.py --fix --prune-dead'
