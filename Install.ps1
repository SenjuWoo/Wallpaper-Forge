[CmdletBinding()]
param(
  [switch]$SkipTests,
  [switch]$DryRun,
  [switch]$NoAgentIntegration,
  [switch]$WithAi
)
# Wallpaper Forge install: the checkout is the install (standard library only, no venv).
# 1) run the offline tests  2) copy the skill into existing agent skill folders (old copy backed up)
# 3) put `wpforge` on PATH through the AI bundle's app_paths.py when present, else add this folder to the user PATH.
# 4) run `wpforge doctor` from this checkout and print its verdict.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not $root) { $root = (Get-Location).Path }
$skillSrc = Join-Path $root 'skills\wallpaper-forge'
$skillTargets = @(
  (Join-Path $env:USERPROFILE '.claude\skills'),
  (Join-Path $env:USERPROFILE '.agents\skills')
) | Where-Object { Test-Path $_ }
# Hermes keeps skills per profile; install into every existing Hermes skills folder too,
# so a fresh Hermes chat in any profile finds the skill (same one-backup rule below).
if ($env:LOCALAPPDATA) {
  $hermesSkills = @()
  $hsDefault = Join-Path $env:LOCALAPPDATA 'hermes\skills'
  if (Test-Path $hsDefault) { $hermesSkills += $hsDefault }
  $profRoot = Join-Path $env:LOCALAPPDATA 'hermes\profiles'
  if (Test-Path $profRoot) {
    $hermesSkills += Get-ChildItem $profRoot -Directory -ErrorAction SilentlyContinue |
      ForEach-Object { Join-Path $_.FullName 'skills' } | Where-Object { Test-Path $_ }
  }
  $skillTargets = @($skillTargets) + $hermesSkills | Select-Object -Unique
}
$bundle = $null
$cands = @($env:UABS_ROOT, (Join-Path $env:LOCALAPPDATA 'Ultimate-AI-Starter-Bundle'))
# The AI bundle records its own location in the machine map ("- This bundle: <path>" or
# "- This bundle (<bundle> below): <path>"; any label before the first colon).
$map = Join-Path $env:USERPROFILE '.uabs\profile\MACHINE-MAP.md'
if (Test-Path $map) {
  $m = Select-String -Path $map -Pattern '^- This bundle\b[^:]*:\s*(.+?)\s*$' | Select-Object -First 1
  if ($m) { $cands += $m.Matches[0].Groups[1].Value }
}
foreach ($c in $cands) {
  if ($c -and (Test-Path (Join-Path $c 'TOOLS\app_paths.py'))) { $bundle = $c; break }
}

Write-Host '== Wallpaper Forge install =='
Write-Host "root: $root"
if ($DryRun) {
  Write-Host 'Dry run: nothing will be changed.'
  if (-not $NoAgentIntegration) { foreach ($t in $skillTargets) { Write-Host "  agent skill: $t\wallpaper-forge" } }
  if ($bundle) { Write-Host "  PATH: python $bundle\TOOLS\app_paths.py --fix" } else { Write-Host "  PATH: add $root to the user PATH" }
  return
}

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { throw 'python not found on PATH (3.10+)' }
# native tools may write to stderr; in Windows PowerShell 5.1 that must not abort under 'Stop'
$ErrorActionPreference = 'Continue'
if (-not $SkipTests) {
  & $py.Source -I (Join-Path $root 'tests\run_tests.py')
  if ($LASTEXITCODE -ne 0) { throw 'tests failed' }
}
if (-not $NoAgentIntegration) {
  foreach ($t in $skillTargets) {
    $dst = Join-Path $t 'wallpaper-forge'
    if (Test-Path $dst) {
      # one rollback copy per agent folder, replaced on every install: backups never pile up
      $bak = Join-Path $env:TEMP ('wpforge-skill-backup-' + (Split-Path (Split-Path $t -Parent) -Leaf).TrimStart('.'))
      if (Test-Path $bak) { Remove-Item -Recurse -Force $bak }
      Get-ChildItem $env:TEMP -Directory -Filter 'wpforge-skill-backup-2*' -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force
      Copy-Item -Recurse -Force $dst $bak
      Remove-Item -Recurse -Force $dst
    }
    New-Item -ItemType Directory -Force -Path $dst | Out-Null
    Copy-Item -Recurse -Force (Join-Path $skillSrc '*') $dst
    Write-Host "skill installed: $dst"
  }
}
if ($bundle) {
  & $py.Source -I (Join-Path $bundle 'TOOLS\app_paths.py') --fix --search-root (Split-Path $root -Parent)
  if ($LASTEXITCODE -ne 0) { Write-Warning 'app_paths.py --fix reported a problem; wpforge.cmd in this folder still works' }
} else {
  # The stored value is read as written (%VARS% not expanded) and written back with its own registry type, so other
  # entries keep their variables; nothing is written when this folder is already listed.
  $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
  $userPath = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
  $kind = if ($userPath) { $key.GetValueKind('Path') } else { [Microsoft.Win32.RegistryValueKind]::ExpandString }
  $have = $userPath -split ';' | Where-Object { $_ -and ([Environment]::ExpandEnvironmentVariables($_).TrimEnd('\') -ieq $root.TrimEnd('\')) }
  if (-not $have) {
    $key.SetValue('Path', (($userPath.TrimEnd(';') + ';' + $root).TrimStart(';')), $kind)
    [Environment]::SetEnvironmentVariable('WPFORGE_PATH_SIGNAL', $null, 'User')   # tells open programs the environment changed
    Write-Host "added $root to the user PATH (open a new shell)"
  }
  $key.Close()
}
& (Join-Path $root 'wpforge.cmd') doctor | Out-Null
$verdict = @{ 0 = 'ok'; 1 = 'forge check failed'; 2 = 'usage error (the launcher could not run doctor)'; 3 = 'forge ok, Wallpaper Engine or capture tooling missing' }[$LASTEXITCODE]
if (-not $verdict) { $verdict = 'unexpected exit code' }
Write-Host "wpforge doctor: $verdict (exit $LASTEXITCODE). Details: wpforge doctor"
if ($WithAi) {
  Write-Host '== AI providers (depth + segmentation): installing into the isolated venv =='
  & (Join-Path $root 'wpforge.cmd') ai setup | Out-Null
  if ($LASTEXITCODE -eq 0) { Write-Host 'AI providers ready: wpforge ai status' } else { Write-Warning "AI provider setup reported a problem (exit $LASTEXITCODE); re-run: wpforge ai setup" }
}
Write-Host 'done. wpforge is on PATH in a new shell.'
