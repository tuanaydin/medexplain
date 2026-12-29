@echo off
call "%~dp0scripts\setup.bat"
if errorlevel 1 (
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m streamlit run app.py
pause
