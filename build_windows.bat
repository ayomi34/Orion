@echo off
echo ============================================
echo  Orion - Windows Build
echo ============================================

:: Orion has no third-party runtime dependencies — only PyInstaller is
:: needed to build the .exe.
echo Installing PyInstaller...
pip install pyinstaller

:: Build with PyInstaller
echo Building executable...
pyinstaller build.spec --clean --noconfirm

echo.
echo Build complete! Executable: dist\Orion.exe
pause
