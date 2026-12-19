# Drumless

把歌曲裡的鼓聲移除，輸出「無鼓版」(drumless) 音檔。

原理：用 [Demucs](https://github.com/facebookresearch/demucs)（`htdemucs_ft`）分離出鼓的音軌，再從原始混音中減去。
讀寫音檔透過內建的 ffmpeg（`imageio-ffmpeg`），不需另外安裝 ffmpeg。

支援格式：mp3, wav, flac, m4a/aac, ogg, opus, wma, aiff, mp4/webm/mkv（取音軌）等。

## 安裝

```powershell
python -m venv .venv
.\.venv\Scripts\pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126
.\.venv\Scripts\pip install -r requirements.txt
```

（沒有 NVIDIA GPU 的話，第一行改成 `pip install torch torchaudio` 即可，用 CPU 跑會慢很多。）

第一次執行會自動下載模型（約 80 MB）。

## 使用

先在 PowerShell 進入專案資料夾：

```powershell
cd D:\Git\Drumless
```

檔名有空格或中文時，請用雙引號包起來。

```powershell
# 單一檔案，輸出在同一資料夾：海嶼妳 (drumless).mp3
.\.venv\Scripts\python drumless.py "海嶼妳.mp3"

# 其他資料夾的檔案（用完整路徑）
.\.venv\Scripts\python drumless.py "D:\Music\某首歌.flac"

# 同時輸出單獨的鼓聲音軌：海嶼妳 (drums).mp3
.\.venv\Scripts\python drumless.py "海嶼妳.mp3" --keep-drums

# 品質稍好（約慢 3 倍），還聽得到殘留的鈸／小鼓時可以試
.\.venv\Scripts\python drumless.py "海嶼妳.mp3" --shifts 3

# 整個資料夾，輸出到 output/，格式轉成 flac
.\.venv\Scripts\python drumless.py "D:\Music\album" -o output -f flac
```

執行時出現 `HF_TOKEN` 的 Warning 可以忽略，不影響結果。

| 參數 | 說明 |
|---|---|
| `-o, --out-dir` | 輸出資料夾（預設：與輸入檔相同） |
| `-f, --format` | 輸出格式 mp3/wav/flac/m4a/ogg/opus…（預設：與輸入相同） |
| `-m, --model` | `htdemucs_ft`（預設，品質最好）、`htdemucs`（較快） |
| `--shifts N` | 多次位移平均，2–5 品質略好、時間 ×N |
| `--keep-drums` | 另外輸出 `(drums)` 鼓聲音軌 |
| `-d, --device` | `cuda` / `cpu`（預設自動） |

輸出會保留原檔的 sample rate、聲道數與 metadata 標籤。
