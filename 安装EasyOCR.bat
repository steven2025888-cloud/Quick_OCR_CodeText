@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo EasyOCR 安装脚本
echo ========================================
echo.

echo [1/3] 更新pip...
python -m pip install --upgrade pip -q

echo [2/3] 安装EasyOCR及依赖...
pip install easyocr torch torchvision -q

echo [3/3] 验证安装...
python -c "import easyocr; print('EasyOCR安装成功')" 2>nul
if %errorlevel% equ 0 (
    echo.
    echo ========================================
    echo [成功] EasyOCR安装完成！
    echo ========================================
    echo.
    echo 首次运行时会自动下载中文和英文模型
    echo 模型文件会保存在: %USERPROFILE%\.EasyOCR\model
) else (
    echo.
    echo ========================================
    echo [失败] EasyOCR安装失败！
    echo ========================================
)

pause
