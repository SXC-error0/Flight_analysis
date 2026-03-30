@echo off
chcp 65001>nul
echo ============================================================
echo        Flights Data Analysis System - 一键启动测试版
echo ============================================================
echo.

echo [1/3] 检测虚拟环境...
if not exist "venv\Scripts\activate.bat" (
    echo [错误] 虚拟环境未在 venv 中找到。正在尝试创建...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [错误] 创建虚拟环境失败，请检查 Python 是否正确安装并添加到系统PATH。
        pause
        exit /b 1
    )
    echo [信息] 虚拟环境创建成功，正在安装依赖...
    call venv\Scripts\activate.bat
    pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo [错误] 依赖安装失败，请检查网络连接或 requirements.txt 文件。
        pause
        exit /b 1
    )
    deactivate
)

echo [2/3] 激活虚拟环境并进行数据库检查与重新生成海量测试/延误航班模拟数据...
echo ------ 这将清空目前所有表中的已存在航班数据... ------
call venv\Scripts\activate.bat
python generate_mock_delays.py
if %errorlevel% neq 0 (
    echo [错误] 数据生成脚本执行失败。
    pause
    exit /b 1
)

echo [3/3] 启动应用...
python run.py
if %errorlevel% neq 0 (
    echo [错误] 应用启动失败。
    pause
    exit /b 1
)

echo.
echo [完成] 系统已成功启动。
pause