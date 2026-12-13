@echo off
setlocal
cd /d "%~dp0"
py -3 -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements-build.txt
python -m pip install .
pyinstaller --noconfirm --clean --windowed --name HOTS_AI_Coach --collect-all heroprotocol --collect-all mpyq src\hots_ai_coach\__main__.py
echo.
echo Build finished. EXE should be in dist\HOTS_AI_Coach\HOTS_AI_Coach.exe
pause
