# Chấm VIMQA (gold_only, test) lần lượt cho cả 13 tệp GGUF, CHẠY TIẾP ĐƯỢC sau khi tắt máy hoặc sập.
# Mỗi mô hình gọi bench/vimqa_eval.py với --resume auto:
#   - đã xong (summary.json có complete=true) thì bỏ qua;
#   - đang dở thì dùng lại thư mục kết quả mới nhất, chỉ hỏi những câu chưa có trong answers.jsonl.
# Tệp chia nhiều phần: ghi tên phần 00001 (llama.cpp tự nạp các phần còn lại).
#
# Sau khi tắt máy / sập, chỉ cần chạy lại đúng một lệnh (từ thư mục gốc dự án):
#   powershell -ExecutionPolicy Bypass -File bench\vimqa_all.ps1
# Một mô hình:
#   powershell -ExecutionPolicy Bypass -File bench\vimqa_all.ps1 -Models qwen2.5-1.5b-instruct-fp16
# Gom kết quả khi xong hết:
#   python -I -X utf8 bench\vimqa_eval.py --compare
#   GPU NVIDIA (bản build CUDA của llama.cpp b13004, -ngl auto):
#   powershell -ExecutionPolicy Bypass -File bench\vimqa_all.ps1 -Backend cuda
#   python -I -X utf8 bench\vimqa_eval.py --backend cuda --compare
param(
    [string]$Data = "C:\Users\doubl\dev\data\vimqa\test.jsonl",
    [string]$ModelDir = "C:\Users\doubl\dev\models",
    [string[]]$Models = @(
        # 8 mô hình chính
        "qwen2.5-1.5b-instruct-q4_0",
        "qwen2.5-0.5b-instruct-q4_k_m",
        "qwen2.5-1.5b-instruct-q4_k_m",
        "qwen2.5-1.5b-instruct-q8_0",
        "qwen2.5-3b-instruct-q4_k_m",
        "qwen2.5-0.5b-instruct-fp16",
        "qwen2.5-1.5b-instruct-fp16",
        "qwen2.5-3b-instruct-fp16-00001-of-00002",
        # 5 mức nén bổ sung
        "qwen2.5-1.5b-instruct-q2_k",
        "qwen2.5-1.5b-instruct-q3_k_m",
        "qwen2.5-1.5b-instruct-q5_k_m",
        "qwen2.5-1.5b-instruct-q6_k",
        "qwen2.5-3b-instruct-q4_0"
    ),
    [int]$Port = 8091,
    [ValidateSet("cpu", "cuda")][string]$Backend = "cpu",
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# Không chạy trùng: nếu đang có một lần chấm VIMQA khác thì dừng (hai lần cùng ghi một answers.jsonl sẽ hỏng).
$running = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -match 'vimqa_eval\.py' -and $_.CommandLine -notmatch '--compare' })
if ($running.Count -gt 0) {
    Write-Warning "Đang có lần chấm VIMQA khác chạy (python PID $($running.ProcessId -join ', ')). Chờ nó xong hoặc tắt nó rồi chạy lại."
    exit 3
}
# Dọn llama-server mồ côi còn giữ cổng (khi python bị tắt đột ngột, llama-server con vẫn sống).
$orphans = @(Get-CimInstance Win32_Process -Filter "Name='llama-server.exe'" |
    Where-Object { $_.CommandLine -match "--port $Port(\s|$)" })
foreach ($o in $orphans) {
    Write-Host "Tắt llama-server mồ côi PID $($o.ProcessId) đang giữ cổng $Port"
    Stop-Process -Id $o.ProcessId -Force
}
if ($orphans.Count -gt 0) { Start-Sleep -Seconds 2 }

$failed = @()
foreach ($m in $Models) {
    $gguf = Join-Path $ModelDir "$m.gguf"
    Write-Host "=== $m  $(Get-Date -Format 'HH:mm:ss')"
    if (-not (Test-Path $gguf)) { Write-Warning "Không thấy $gguf, bỏ qua"; $failed += $m; continue }
    & $Python -I -X utf8 bench\vimqa_eval.py --backend $Backend --data $Data --model $gguf --n 0 --port $Port --resume auto
    # Một mô hình lỗi thì ghi lại và chấm tiếp mô hình sau (chạy qua đêm không bị kẹt); chạy lại lệnh sẽ làm tiếp phần dở.
    if ($LASTEXITCODE -ne 0) { Write-Warning "$m kết thúc với mã $LASTEXITCODE"; $failed += $m }
}
if ($failed.Count -gt 0) {
    Write-Warning "Chưa xong: $($failed -join ', '). Chạy lại đúng lệnh này để làm tiếp."
    exit 1
}
Write-Host "=== Xong cả $($Models.Count) mô hình  $(Get-Date -Format 'HH:mm:ss')"
