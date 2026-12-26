@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "NoDefaultCurrentDirectoryInExePath=1"
set "errorlevel="
set "runner="
set "checkonly="
if /i "%~1"=="check" set "checkonly=1"
py -3 -I -B -X utf8 -c "import sys,sqlite3;sys.exit(sys.platform!='win32' or sys.version_info<(3,10))" >nul 2>&1
if not errorlevel 1 set "runner=py -3"
if defined runner goto run
python -I -B -X utf8 -c "import sys,sqlite3;sys.exit(sys.platform!='win32' or sys.version_info<(3,10))" >nul 2>&1
if not errorlevel 1 set "runner=python"
if defined runner goto run
echo Native Windows Python 3.10+ with SQLite is required. Open the HTML file for an offline demo.
set "result=2"
if defined checkonly goto done
set "demo="
for %%f in (*.html) do (
 if defined demo goto done
 set "demo=%%~ff"
)
if defined demo start "" "%demo%"
goto done
:run
if defined checkonly goto check
%runner% -I -B -X utf8 scripts\start.py --guide
set "result=%errorlevel%"
goto done
:check
%runner% -I -B -X utf8 scripts\selfcheck.py
set "result=%errorlevel%"
:done
popd
if not defined checkonly pause
exit /b %result%
