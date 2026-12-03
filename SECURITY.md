# Security policy

## Supported versions

Only the latest release receives fixes.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting: **Security** tab -> **Report a vulnerability** on
https://github.com/SenjuWoo/Wallpaper-Forge. Please do not open a public issue for a security problem, and do not
include personal paths, Steam account data or credentials in a report.

## Scope

Wallpaper Forge runs locally, opens no network connections and needs no credentials. It starts `wallpaper64.exe` and
`powershell.exe` with argument lists (never a shell string) and writes only inside the project folder you give it
(plus a temporary folder for `sweep`, removed afterwards).
