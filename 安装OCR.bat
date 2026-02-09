@echo off
chcp 65001 >nul
echo ========================================
echo OCR功能安装向导
echo ========================================
echo.

echo 正在检查Tesseract是否已安装...
tesseract --version >nul 2>&1
if %errorlevel% equ 0 (
    echo [√] Tesseract已安装
    tesseract --version
    echo.
    echo OCR功能已就绪！可以使用F2快捷键进行OCR识别
    pause
    exit /b 0
)

echo [×] Tesseract未安装
echo.
echo ========================================
echo 安装步骤：
echo ========================================
echo.
echo 1. 点击下方链接下载Tesseract安装程序
echo.
echo 2. 运行安装程序
echo    - 勾选 "Chinese - Simplified" 语言包
echo    - 使用默认安装路径
echo.
echo 3. 安装完成后重新运行此脚本检查
echo.
echo ========================================
echo.

set /p download="是否现在打开下载页面？(Y/N): "
if /i "%download%"=="Y" (
    echo.
    echo 正在打开下载页面...
    start https://digi.bib.uni-mannheim.de/tesseract/tesseract-ocr-w64-setup-5.3.3.20231005.exe
    echo.
    echo 下载完成后，运行安装程序
    echo 安装时记得勾选 "Chinese - Simplified" 语言包
)

echo.
pause
