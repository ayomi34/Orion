@echo off
echo ============================================
echo  Orion - Windows Build
echo ============================================

:: Install dependencies
echo Installing dependencies...
pip install -r requirements.txt
pip install pyinstaller

:: Build with PyInstaller
echo Building executable...
pyinstaller build.spec --clean --noconfirm

echo.
echo Build complete! Executable in: dist\Orion\Orion.exe
pause
