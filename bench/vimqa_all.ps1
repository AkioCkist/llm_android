# Chấm VIMQA (gold_only, test) lần lượt cho nhiều tệp GGUF, chạy tiếp được sau khi tắt máy.
# Mỗi mô hình gọi bench/vimqa_eval.py với --resume auto (đã xong thì bỏ qua, dở thì chạy tiếp).
# Tệp chia nhiều phần: ghi tên phần 00001 (llama.cpp tự nạp các phần còn lại).
#
# Ví dụ (từ thư mục gốc dự án):
#   powershell -ExecutionPolicy Bypass -File bench\vimqa_all.ps1
#   powershell -ExecutionPolicy Bypass -File bench\vimqa_all.ps1 -Models qwen2.5-1.5b-instruct-fp16
#   python -I -X utf8 bench\vimqa_eval.py --compare
param(
    [string]$Data = "C:\Users\doubl\dev\data\vimqa\test.jsonl",
    [string]$ModelDir = "C:\Users\doubl\dev\models",
    [string[]]$Models = @(
        "qwen2.5-1.5b-instruct-q4_0",
        "qwen2.5-0.5b-instruct-q4_k_m",
        "qwen2.5-1.5b-instruct-q4_k_m",
        "qwen2.5-1.5b-instruct-q8_0",
        "qwen2.5-3b-instruct-q4_k_m",
        "qwen2.5-0.5b-instruct-fp16",
        "qwen2.5-1.5b-instruct-fp16",
        "qwen2.5-3b-instruct-fp16-00001-of-00002"
    ),
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

foreach ($m in $Models) {
    $gguf = Join-Path $ModelDir "$m.gguf"
    Write-Host "=== $m  $(Get-Date -Format 'HH:mm:ss')"
    if (-not (Test-Path $gguf)) { Write-Warning "Không thấy $gguf, bỏ qua"; continue }
    & $Python -I -X utf8 bench\vimqa_eval.py --data $Data --model $gguf --n 0 --resume auto
    if ($LASTEXITCODE -ne 0) { Write-Warning "$m kết thúc với mã $LASTEXITCODE"; exit $LASTEXITCODE }
}
Write-Host "=== Xong  $(Get-Date -Format 'HH:mm:ss')"
