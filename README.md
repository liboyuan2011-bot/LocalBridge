# Vivid Player 弹幕 API

这是一个供 Vivid Player 使用的弹弹play API v2 签名代理。它把 AppSecret 留在服务器上，原样转发媒体识别、搜索和弹幕结果，并对成功的查询做内存缓存。

## 需要先准备

在弹弹play开发者中心申请 `AppId` 和 `AppSecret`：<https://dev.dandanplay.com/>。不要把 `.env` 上传到 GitHub，也不要把密钥直接填进 Vivid Player。

## Windows 本机运行（无需 Docker）

最简单的方法是先填写 `.env`，然后双击 `start-server.cmd`。首次启动会自动安装组件；黑色窗口必须保持打开。

在项目目录打开 PowerShell：

```powershell
Copy-Item .env.example .env
notepad .env
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

在记事本中填入真实的 AppId 和 AppSecret 并保存。随后启动：

```powershell
$lines = Get-Content .env
foreach ($line in $lines) { if ($line -match '^([^#=]+)=(.*)$') { [Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process') } }
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

浏览器访问 <http://127.0.0.1:8000/>，看到 `"configured":true` 表示配置成功。

## Docker 部署

复制配置并填写密钥：

```powershell
Copy-Item .env.example .env
notepad .env
docker compose up -d --build
```

若部署到公网，应在它前面配置带 HTTPS 的反向代理，并限制访问来源。缓存默认 3 小时；服务重启后缓存会清空。

## 填入 Vivid Player

打开 Vivid Player 的“设置 → 弹幕/在线弹幕 → 自定义弹幕 API（兼容 dandanplay）”，填写 API **根地址**：

- Vivid Player 与服务在同一台电脑：`http://127.0.0.1:8000`
- 局域网另一台设备访问：`http://电脑局域网IP:8000`
- 公网部署：`https://你的域名`

不要在末尾添加 `/api/v2`、`/match` 或 `/comment`，也不需要填写 AppId/AppSecret。保存后重新打开视频。Windows 防火墙若询问是否允许 Python/Docker 访问网络，请允许“专用网络”。

> Vivid Player 没有公开完整的弹幕 API 调用文档；本服务依据其界面所称的“兼容 dandanplay”实现官方 API v2 的原始路径和响应格式。如果你的版本要求填写的是包含 `/api/v2` 的地址，请以播放器输入框旁的示例为准，并反馈版本号和网络日志。

## 已开放接口

- `POST /api/v2/match`、`POST /api/v2/match/batch`
- `GET /api/v2/search/*`
- `GET /api/v2/comment/{episodeId}`
- `GET /api/v2/bangumi/*`
- `GET /health`

其他接口默认返回 404，避免这个服务被用作任意代理。上游超时返回 504、连接失败返回 502、未配置凭证返回 503。响应头 `X-Cache` 会显示 `HIT` 或 `MISS`。

## 快速检查

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod "http://127.0.0.1:8000/api/v2/search/anime?keyword=葬送的芙莉莲"
```

文件识别的 Hash 是视频前 16 MiB 的 MD5，由播放器计算并提交；服务只负责安全转发。
