@echo off
chcp 65001 >nul
echo.
echo ========================================
echo 安装文本替换工具依赖
echo ========================================
echo.

REM 检查 Python 是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo ✗ 未找到 Python，请先安装 Python 3.8+
    pause
    exit /b 1
)

echo ✓ 已检测到 Python
python --version

echo.
echo 正在安装依赖包...
echo.

REM 升级 pip
echo [1/2] 升级 pip...
python -m pip install --upgrade pip -q

REM 安装依赖
echo [2/2] 安装依赖包...
python -m pip install -r requirements.txt

if errorlevel 1 (
    echo.
    echo ✗ 安装失败，请检查网络连接
    pause
    exit /b 1
)

echo.
echo ========================================
echo ✓ 依赖安装完成！
echo ========================================
echo.
echo 现在可以运行程序了：
echo   python main.py
echo.
pause
