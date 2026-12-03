@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Wallpaper Forge launcher: the checkout is the install. Standard library only, no venv.
rem -I -S: isolated. Neither the current folder, PYTHONPATH nor site-packages is on sys.path, so a file named json.py
rem (or any module name) beside the wallpaper you are working on can never run inside the forge. The source folder is
rem handed over in an environment variable: no path is pasted into code, so spaces, ! and ( ) in it are harmless.
rem No parenthesized block around the python call: %ERRORLEVEL% inside one is expanded before python runs.
set "WPFORGE_ROOT=%~dp0"
python -I -S -c "import os,sys;sys.path.insert(0,os.path.join(os.environ['WPFORGE_ROOT'],'src'));from wpforge.cli import main;sys.exit(main())" %*
exit /b %ERRORLEVEL%
