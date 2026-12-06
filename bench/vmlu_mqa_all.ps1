# Chấm Vi-MQA lần lượt cho nhiều tệp GGUF, chạy tiếp được sau khi tắt máy.
#
# Mỗi mô hình gọi bench/vmlu_mqa.py với --resume auto:
# - mô hình đã chấm xong thì bỏ qua,
# - mô hình đang dở thì chạy tiếp các câu còn thiếu,
# - mô hình chưa chấm thì chạy mới.
# Vì vậy sau khi tắt máy chỉ cần chạy lại đúng lệnh cũ.
#
# Ví dụ (từ thư mục gốc dự án):
#   powershell -ExecutionPolicy Bypass -File bench\vmlu_mqa_all.ps1
#   powershell -ExecutionPolicy Bypass -File bench\vmlu_mqa_all.ps1 -Data C:\Users\doubl\dev\data\vmlu\vi-mqa-v1.5\test.jsonl
param(
    [string]$Data = "C:\Users\doubl\dev\data\vmlu\vi-mqa-v1.5\devvalid.jsonl",
    [string]$ModelDir = "C:\Users\doubl\dev\models",
    [string[]]$Models = @(
        "qwen2.5-1.5b-instruct-q4_0",
        "qwen2.5-0.5b-instruct-q4_k_m",
        "qwen2.5-1.5b-instruct-q4_k_m",
        "qwen2.5-1.5b-instruct-q8_0",
        "qwen2.5-3b-instruct-q4_k_m"
    ),
    [string]$AnswerMode = "format",
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

foreach ($m in $Models) {
    $gguf = Join-Path $ModelDir "$m.gguf"
    Write-Host "=== $m  $(Get-Date -Format 'HH:mm:ss')"
    if (-not (Test-Path $gguf)) { Write-Warning "Không thấy $gguf, bỏ qua"; continue }
    & $Python -I -X utf8 bench\vmlu_mqa.py --data $Data --model $gguf --n 0 --answer-mode $AnswerMode --resume auto
    if ($LASTEXITCODE -ne 0) { Write-Warning "$m kết thúc với mã $LASTEXITCODE"; exit $LASTEXITCODE }
}
Write-Host "=== Xong  $(Get-Date -Format 'HH:mm:ss')"
