@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Wallpaper Forge launcher: the checkout is the install. Standard library only, no venv.
rem No parenthesized block around the python call: %ERRORLEVEL% inside one is expanded before python runs.
set "WPFORGE_ROOT=%~dp0"
set "PYTHONPATH=%WPFORGE_ROOT%src"
python -m wpforge %*
exit /b %ERRORLEVEL%
