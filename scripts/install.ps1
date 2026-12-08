param([string]$Python = 'python', [switch]$CheckOnly)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $projectRoot
$pythonPath = Join-Path $projectRoot '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $pythonPath)) {
    & $Python -c "import sys; assert sys.version_info >= (3,11), 'Python 3.11 or newer required'"
    if ($LASTEXITCODE -ne 0) { throw '请安装 Python 3.11 或更高版本，并确认 python 命令可用。' }
    if ($CheckOnly) { throw '尚未创建虚拟环境，请先运行安装。' }
    & $Python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw '创建虚拟环境失败。' }
}
if (!$CheckOnly) {
    & $pythonPath -m pip install -r backend/requirements-lock.txt
    if ($LASTEXITCODE -ne 0) { throw '依赖安装失败；检查网络后可重新执行安装，不会重置业务数据。' }
}
if (!(Test-Path -LiteralPath 'frontend/dist/index.html')) { throw '缺少前端构建，请使用完整部署包。' }
& $pythonPath -m pip check
if ($LASTEXITCODE -ne 0) { throw '依赖一致性检查失败。' }
Write-Host '依赖检查完成。首次安装请运行 scripts/init.ps1 创建管理员，再运行 scripts/start.ps1。'
Write-Host '已有数据请先备份再启动；本安装脚本不会初始化或重置账号。'
