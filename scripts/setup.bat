@echo off
cd /d "%~dp0.."
chcp 65001 >nul
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
)
if not exist ".venv\Scripts\python.exe" (
  echo Python bulunamadi. python.org adresinden Python 3.12 veya ustunu kurun.
  exit /b 1
)
".venv\Scripts\python.exe" -c "import sys; sys.exit(sys.version_info < (3, 12))"
if errorlevel 1 (
  echo Python 3.12 veya ustu gerekli. Kurduktan sonra .venv klasorunu silip yeniden deneyin.
  exit /b 1
)
fc /b requirements.txt ".venv\installed.txt" >nul 2>nul
if errorlevel 1 (
  echo Paketler kuruluyor, birkac dakika surebilir...
  ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
  if errorlevel 1 exit /b 1
  copy /y requirements.txt ".venv\installed.txt" >nul
)
if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo Acilan dosyada GEMINI_API_KEY= satirinin sonuna anahtarinizi yapistirin, kaydedip kapatin.
  notepad ".env"
)
exit /b 0
