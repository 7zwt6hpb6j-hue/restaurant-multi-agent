# 完整功能一键准备脚本（Windows PowerShell）
# 用法：在项目根目录执行  .\scripts\setup_full.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

Write-Host "=== 1. 检查 Docker ===" -ForegroundColor Cyan
docker --version
if ($LASTEXITCODE -ne 0) {
    Write-Host "请先安装 Docker Desktop: https://www.docker.com/products/docker-desktop/" -ForegroundColor Red
    exit 1
}

Write-Host "`n=== 2. 启动 MySQL + Redis + Milvus ===" -ForegroundColor Cyan
docker compose up -d
Write-Host "等待服务就绪（约 30-60 秒）..."
Start-Sleep -Seconds 30

Write-Host "`n=== 3. 创建 .env ===" -ForegroundColor Cyan
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "已创建 .env，请编辑 LLM_API_KEY 后重新启动应用" -ForegroundColor Yellow
} else {
    Write-Host ".env 已存在，跳过"
}

Write-Host "`n=== 4. Python 依赖 ===" -ForegroundColor Cyan
& ".\.venv\Scripts\pip" install -r requirements.txt

Write-Host "`n=== 5. 可选：高质量 Embedding（需下载约 500MB 模型）===" -ForegroundColor Cyan
Write-Host "pip install sentence-transformers   # 按需手动执行"

Write-Host "`n=== 完成 ===" -ForegroundColor Green
Write-Host "1. 编辑 .env 填入 LLM_API_KEY"
Write-Host "2. 运行: .\.venv\Scripts\python main.py"
Write-Host "3. 访问: http://127.0.0.1:8000/docs"
