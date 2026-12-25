@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
py -3 -I -B -X utf8 -c "import sys,sqlite3;sys.exit(sys.version_info<(3,10))" >nul 2>&1
if not errorlevel 1 (
 if /i "%~1"=="check" (py -3 -I -B -X utf8 scripts\selfcheck.py) else (py -3 -I -B -X utf8 scripts\start.py --guide)
 goto done
)
python -I -B -X utf8 -c "import sys,sqlite3;sys.exit(sys.version_info<(3,10))" >nul 2>&1
if not errorlevel 1 (
 if /i "%~1"=="check" (python -I -B -X utf8 scripts\selfcheck.py) else (python -I -B -X utf8 scripts\start.py --guide)
 goto done
)
echo Python 3.10+ with SQLite is required. Open the HTML file for an offline demo.
for %%f in (*.html) do start "" "%%~ff"
:done
popd
pause
