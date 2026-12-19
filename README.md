# Drumless

把歌曲裡的鼓聲移除，輸出「無鼓版」(drumless) 音檔。

品質：一律以 3 次位移平均 (`shifts=3`) 處理，降低殘留與雜音。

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

## 圖形介面（拖拉檔案）

雙擊專案資料夾裡的 **`Drumless.bat`** 開啟視窗，然後：

1. 把音樂檔案或整個資料夾拖到視窗上方的區域（或點一下該區域選擇檔案），檔案會列在清單中顯示「Ready／就緒」。
2. 按 **Start／開始** 開始處理。輸出資料夾、格式等設定在按下開始時才套用，加入檔案後仍可修改。
3. 完成後雙擊清單中的項目，可在檔案總管中顯示輸出檔；選取項目按 **Remove／移除**（或 Delete 鍵）可從清單移除。

- **輸出資料夾**：預設為專案根目錄下的 `Output\`，可用「變更…」修改，「預設」改回預設值，「開啟」直接打開資料夾。
- **輸出檔名**：`[drumless] 原檔名.mp3`；勾選「同時輸出鼓聲音軌」會另外產生 `[drums] 原檔名.mp3`。
- **輸出格式**：預設與原檔相同，也可選 MP3 / FLAC / WAV / M4A。
- **語言**：右上角可切換 English／中文，預設英文。
- 設定會自動記住（存在 `settings.json`，不會進 git）。

## 命令列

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

# 想要更快（品質稍差）
.\.venv\Scripts\python drumless.py "海嶼妳.mp3" --shifts 1

# 整個資料夾，輸出到 output/，格式轉成 flac
.\.venv\Scripts\python drumless.py "D:\Music\album" -o output -f flac
```

執行時出現 `HF_TOKEN` 的 Warning 可以忽略，不影響結果。

| 參數 | 說明 |
|---|---|
| `-o, --out-dir` | 輸出資料夾（預設：與輸入檔相同） |
| `-f, --format` | 輸出格式 mp3/wav/flac/m4a/ogg/opus…（預設：與輸入相同） |
| `-m, --model` | `htdemucs_ft`（預設，品質最好）、`htdemucs`（較快） |
| `--shifts N` | 位移平均的次數（預設 3；1 最快但品質稍差） |
| `--keep-drums` | 另外輸出 `(drums)` 鼓聲音軌 |
| `-d, --device` | `cuda` / `cpu`（預設自動） |

輸出會保留原檔的 sample rate、聲道數與 metadata 標籤。
