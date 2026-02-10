@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo 文本自动替换工具 - 打包脚本（模块化版本）
echo ========================================
echo.

echo [1/6] 关闭运行中的程序...
taskkill /F /IM 文本自动替换工具.exe >nul 2>&1
taskkill /F /IM test_space.exe >nul 2>&1
taskkill /F /IM main.exe >nul 2>&1

echo [2/6] 清理旧的构建文件...
rmdir /s /q build >nul 2>&1
rmdir /s /q dist >nul 2>&1

echo [3/6] 安装依赖...
pip install -q -r requirements.txt

echo [4/6] 安装PyInstaller...
pip install -q pyinstaller

echo [5/6] 打包程序...
python -m PyInstaller main.py ^
    --windowed ^
    --onefile ^
    --hidden-import=pynput ^
    --hidden-import=pyperclip ^
    --hidden-import=PIL ^
    --hidden-import=pynput.keyboard._win32 ^
    --add-data "logo.jpg:." ^
    --add-data "replacements.json:." ^
    --add-data "settings.json:." ^
    --add-data "ocr_module.py:." ^
    --add-data "replacer_module.py:." ^
    -y

echo [6/6] 验证输出...
if exist dist\main.exe (
    echo 复制配置文件...
    copy replacements.json dist\ >nul 2>&1
    copy settings.json dist\ >nul 2>&1
    copy logo.jpg dist\ >nul 2>&1
    copy ocr_module.py dist\ >nul 2>&1
    copy replacer_module.py dist\ >nul 2>&1
    
    echo.
    echo ========================================
    echo [成功] 打包完成！
    echo ========================================
    echo.
    echo 程序位置: dist\main.exe
    echo 配置文件已复制到: dist\replacements.json, dist\settings.json, dist\logo.jpg
    echo 模块文件已复制到: dist\ocr_module.py, dist\replacer_module.py
) else (
    echo.
    echo ========================================
    echo [失败] 打包失败！
    echo ========================================
)

pause
