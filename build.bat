@echo off
chcp 65001 >nul
echo 正在安装PyInstaller...
pip install pyinstaller -q

echo 正在打包程序...
pyinstaller --onefile ^
  --windowed ^
  --name "文本自动替换工具" ^
  --icon=NONE ^
  --add-data "replacements.json:." ^
  --add-data "settings.json:." ^
  --hidden-import=PyQt5 ^
  --hidden-import=pynput ^
  --hidden-import=pyperclip ^
  --hidden-import=PIL ^
  test_space.py

echo.
echo 打包完成！
echo 程序位置: dist\文本自动替换工具.exe
echo.
pause
