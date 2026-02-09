@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo 文本自动替换工具 - EXE打包脚本
echo ========================================
echo.

REM 检查Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到Python，请先安装Python
    pause
    exit /b 1
)

echo [1/3] 安装PyInstaller...
pip install pyinstaller -q
if errorlevel 1 (
    echo [错误] PyInstaller安装失败
    pause
    exit /b 1
)

echo [2/3] 清理旧的构建文件...
if exist build rmdir /s /q build >nul 2>&1
if exist dist rmdir /s /q dist >nul 2>&1
if exist "文本自动替换工具.spec" del "文本自动替换工具.spec" >nul 2>&1

echo [3/3] 打包程序...
pyinstaller --onefile ^
  --windowed ^
  --name "文本自动替换工具" ^
  --add-data "replacements.json:." ^
  --add-data "settings.json:." ^
  --hidden-import=PyQt5 ^
  --hidden-import=pynput ^
  --hidden-import=pyperclip ^
  --hidden-import=PIL ^
  --distpath=dist ^
  test_space.py

if errorlevel 1 (
    echo.
    echo [错误] 打包失败
    pause
    exit /b 1
)

echo.
echo ========================================
echo [成功] 打包完成！
echo ========================================
echo.
echo 程序位置: dist\文本自动替换工具.exe
echo.
echo 注意事项:
echo 1. 需要安装Tesseract-OCR才能使用OCR功能
echo 2. 首次运行会在当前目录创建配置文件
echo 3. 可以将exe复制到其他位置运行
echo.
pause
