@echo off
cd /d "%~dp0"
py -3.13 -m pip install UnityPy TypeTreeGeneratorAPI pyinstaller
py -3.13 -m PyInstaller --onefile --clean --name 5omedayVitaInstaller --collect-all UnityPy --collect-all TypeTreeGeneratorAPI --collect-all fmod_toolkit --collect-all pyfmodex --collect-all archspec installer.py
echo.
echo If there were no errors, the program is in the "dist" folder.
pause
