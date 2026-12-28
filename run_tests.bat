 @echo off
rem Kullanim: run_tests.bat  (gelistirme kumesi)  ya da  run_tests.bat final_test
call "%~dp0scripts\setup.bat"
if errorlevel 1 (
  pause
  exit /b 1
)
set SPLIT=%1
if "%SPLIT%"=="" set SPLIT=development
".venv\Scripts\python.exe" scripts\download_data.py
if errorlevel 1 (
  pause
  exit /b 1
)
".venv\Scripts\python.exe" evaluation\run_evaluation.py --split %SPLIT% --archive test_results.zip
pause
