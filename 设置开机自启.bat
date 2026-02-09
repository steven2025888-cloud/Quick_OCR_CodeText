@echo off
chcp 65001 >nul

echo ========================================
echo 设置开机自启
echo ========================================
echo.

REM 获取当前目录
cd /d "%~dp0"

REM 检查exe是否存在
if not exist "dist\文本自动替换工具.exe" (
    echo [错误] 未找到exe文件
    echo 请先运行打包.bat生成exe
    pause
    exit /b 1
)

REM 获取完整路径
for /f "delims=" %%i in ('cd') do set "CURRENT_DIR=%%i"
set "EXE_PATH=%CURRENT_DIR%\dist\文本自动替换工具.exe"

echo 正在设置开机自启...
echo exe路径: %EXE_PATH%
echo.

REM 添加到注册表
reg add "HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run" /v "TextReplacer" /t REG_SZ /d "%EXE_PATH%" /f

if errorlevel 1 (
    echo [错误] 设置失败
    pause
    exit /b 1
)

echo.
echo ========================================
echo [成功] 开机自启已设置！
echo ========================================
echo.
echo 下次开机时会自动启动程序
echo.
pause
