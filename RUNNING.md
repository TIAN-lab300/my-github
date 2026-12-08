# Windows 安装与启动

本版本为试用部署包，需要联网安装 Python 依赖。支持范围以实际验收记录为准；独立电脑从零安装尚待验收。

## 首次安装

“启动本地版.cmd”会在服务监听成功后打开默认浏览器。启动窗口需保持开启；若浏览器没有自动打开，可手动访问下方网址。命令行启动可用 scripts/start.ps1 -OpenBrowser，指定端口时浏览器地址会同步调整。

也可以依次双击“安装与检查.cmd”“初始化管理员.cmd”“启动本地版.cmd”。安装需要联网，初始化窗口会显示一次随机临时密码。出现错误时窗口会保留提示。启动后打开 http://127.0.0.1:8000/，并保持服务窗口开启。

1. 安装 64 位 Python 3.11 或更高版本，在终端确认 `python --version`。建议先使用项目验证过的解释器版本。
2. 解压到可写目录，例如 `D:\知行`，打开该目录的 PowerShell。
3. 运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\install.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\init.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

初始化仅创建管理员；妥善保存终端本次显示的随机临时密码，首次登录须改密。重复初始化不覆盖已有密码。安装脚本不会重置数据库。

浏览器访问 http://127.0.0.1:8000/ 。保持服务窗口开启，按 Ctrl+C 停止。不要通过关闭浏览器代替停止服务。

## 云端搜索版

在项目目录双击“启动云端搜索版.cmd”，按提示输入自己的百炼密钥。输入不回显，密钥只传入当前服务进程。随后管理员在模型配置页登记兼容接口和账号可用的模型，执行能力试验并按平台流程启用。

选择服务商不等于自动创建模型配置。模型连通、联网搜索和内容质量是不同检查项。试评功能仍处于实验阶段，内容审核通过也不会自动进入正式路径。

其他服务商可用 `scripts/start-cloud.ps1 -Provider OpenAI` 或 `-Provider DeepSeek`；搜索适配器需另行配置。`.env.example` 只是变量说明，程序不会自动读取该文件中的值。

## 数据与模型目录

默认业务数据为 `backend/data`；使用其他目录时，在同一个 PowerShell 进程中设置后再初始化/启动：

```powershell
$env:ZHIXING_DATA = 'D:\知行数据'
$env:ZHIXING_MODEL_DIR = 'D:\知行模型'
```

部署包不含本机业务库、真实账号、课程库、模型权重或密钥。正常初始化不会复制原开发机的课程。OCR、语音转写和向量功能依赖额外模型文件及下载网络；准备命令为：

```powershell
$env:PYTHONPATH = 'backend'
.\.venv\Scripts\python.exe -m app.cli prepare-models
```

代码运行/判题还需要 Docker 与指定镜像。未准备这些条件时，不应将对应能力列为可用。

## 局域网试用

先完成本机初始化和启动验收，停止本机服务后运行 `scripts/start-lan.ps1`。默认端口8001，按终端显示的局域网地址访问；仅允许可信专用网络的防火墙访问。本入口绑定所有网卡，不适合作为直接公网发布方案。局域网入口目前不自动迁移，升级后应先用本机启动器完成迁移检查。

## 常见问题

- 找不到 Python：安装解释器并检查 PATH，或使用 `install.ps1 -Python '完整python.exe路径'`。
- 依赖安装失败：保留报错，检查下载网络后重跑安装；无需删除业务库。
- 端口占用：停止旧服务，或使用 `scripts/start.ps1 -Port 8002`。
- 页面还是旧版：确认实际启动目录和服务进程，重启服务后刷新网页。
- 模型认证/配额/网络错误：核对供应商账号、环境变量和服务连接；不要把密钥贴入反馈截图。
- 试评结构通过：仅表示字段、任务边界等通过检查，仍需内容复核。

详见 [使用说明](docs/deployment/使用说明.md) 和 [升级备份恢复](docs/deployment/升级备份恢复.md)。
