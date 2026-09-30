@echo off
setlocal
set "POLVO_DIR=%~dp0"
where py >nul 2>nul && (py -3 "%POLVO_DIR%polvo.py" %* & exit /b)
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul && (python "%POLVO_DIR%polvo.py" %* & exit /b)
echo Python 3.8+ nao encontrado. Instale em https://www.python.org/downloads/
echo (marque a opcao "Add python.exe to PATH" durante a instalacao).
exit /b 1
