@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo 已生成 .env。请先用记事本填写 DANDANPLAY_APP_ID 和 DANDANPLAY_APP_SECRET。
  start "" notepad.exe ".env"
  pause
  exit /b 1
)

findstr /r /c:"^DANDANPLAY_APP_ID=$" /c:"^DANDANPLAY_APP_SECRET=$" /c:"请替换" ".env" >nul
if not errorlevel 1 (
  echo .env 中的 AppId 或 AppSecret 尚未填写。
  start "" notepad.exe ".env"
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo 首次运行，正在安装所需组件……
  py -m venv .venv
  if errorlevel 1 goto :failed
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto :failed
)

echo.
echo 弹幕服务正在运行：http://127.0.0.1:8000
echo 请保持此窗口打开；关闭窗口会停止服务。
echo.
start "" "http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --env-file .env
exit /b %errorlevel%

:failed
echo 安装或启动失败，请把本窗口的报错截图发给 Codex。
pause
exit /b 1
