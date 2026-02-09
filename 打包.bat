@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo 文本自动替换工具 - 打包脚本
echo ========================================
echo.

REM 检查Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到Python
    pause
    exit /b 1
)

echo [1/6] 关闭运行中的程序...
taskkill /F /IM "文本自动替换工具.exe" >nul 2>&1
timeout /t 1 >nul

echo [2/6] 清理旧的构建文件...
if exist build rmdir /s /q build 2>nul
if exist dist rmdir /s /q dist 2>nul
if exist "文本自动替换工具.spec" del "文本自动替换工具.spec" 2>nul
if exist __pycache__ rmdir /s /q __pycache__ 2>nul

echo [3/6] 安装依赖...
pip install -r requirements.txt -q
if errorlevel 1 (
    echo [错误] 依赖安装失败
    pause
    exit /b 1
)

echo [4/6] 安装PyInstaller...
pip install pyinstaller --upgrade -q
if errorlevel 1 (
    echo [错误] PyInstaller安装失败
    pause
    exit /b 1
)

echo [5/6] 打包程序...
pyinstaller --onefile ^
  --windowed ^
  --name "文本自动替换工具" ^
  --add-data "replacements.json:." ^
  --add-data "settings.json:." ^
  --add-data "logo.jpg:." ^
  --icon=logo.ico ^
  --hidden-import=PyQt5 ^
  --hidden-import=PyQt5.QtWidgets ^
  --hidden-import=PyQt5.QtCore ^
  --hidden-import=PyQt5.QtGui ^
  --hidden-import=pynput ^
  --hidden-import=pynput.keyboard ^
  --hidden-import=pyperclip ^
  --hidden-import=PIL ^
  --hidden-import=PIL.Image ^
  --distpath=dist ^
  --workpath=build ^
  test_space.py

if errorlevel 1 (
    echo.
    echo [错误] 打包失败，请检查错误信息
    pause
    exit /b 1
)

echo [6/6] 验证输出...
if exist "dist\文本自动替换工具.exe" (
    echo 复制配置文件...
    copy replacements.json dist\ >nul 2>&1
    copy settings.json dist\ >nul 2>&1
    copy logo.jpg dist\ >nul 2>&1
    echo.
    echo ========================================
    echo [成功] 打包完成！
    echo ========================================
    echo.
    echo 程序位置: dist\文本自动替换工具.exe
    echo 配置文件已复制到: dist\replacements.json, dist\settings.json, dist\logo.jpg
    echo.
) else (
    echo.
    echo [错误] 未找到生成的exe文件
    pause
    exit /b 1
)

pause
