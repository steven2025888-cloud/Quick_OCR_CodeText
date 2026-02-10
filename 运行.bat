@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

if not exist ".venv" (
    echo 正在创建虚拟环境...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    python -m pip install --upgrade pip -q
    python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu -q
    python -m pip install -r requirements.txt -q
)

set PYTHONIOENCODING=utf-8
.venv\Scripts\python.exe main.py
