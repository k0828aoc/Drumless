# Drumless

Remove the drums from any song and get a drumless version back.

**How it works:** [Demucs](https://github.com/facebookresearch/demucs) (`htdemucs_ft`) separates out the drum track, which is then subtracted from the original mix. Separation always runs with 3 random-shift passes averaged together (`shifts=3`) for fewer artifacts and less drum bleed. Audio is read and written through a bundled ffmpeg (`imageio-ffmpeg`), so there is nothing else to install.

**Supported formats:** mp3, wav, flac, m4a/aac, ogg, opus, wma, aiff, and the audio track of mp4/webm/mkv.

Everything except the drums is left as it was: length, tempo, pitch, sample rate, channels, level, tags and cover art.

## Installation

Requires Python 3.10+ on Windows.

```powershell
git clone https://github.com/k0828aoc/Drumless.git
cd Drumless
python -m venv .venv
.\.venv\Scripts\pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu126
.\.venv\Scripts\pip install -r requirements.txt
```

No NVIDIA GPU? Install with plain `pip install torch torchaudio` instead. It runs on the CPU, but much more slowly.

The model (about 80 MB) is downloaded automatically on first use.

## GUI (drag and drop)

Double-click **`Drumless.bat`** in the project folder to open the app, then:

1. Drag music files or whole folders onto the area at the top of the window (or click it to choose files). They appear in the list as **Ready**.
2. Press **Start**. The output folder and format are read when you press Start, so you can still change them after adding files.
3. When a file is done, double-click it to show the output in File Explorer. Select items and press **Remove** (or the Delete key) to take them off the list.

- **Output folder:** defaults to `Output\` in the project folder. Use **Change…** to pick another, **Default** to switch back, and **Open** to open it.
- **File names:** `[drumless] <original name>`. With **Also save the drum track** ticked, you also get `[drums] <original name>`.
- **Output format:** same as the original by default, or MP3 / FLAC / WAV / M4A.
- **Language:** English or 中文, from the menu in the top-right corner (English by default).
- Settings are remembered between sessions (in `settings.json`, which is not tracked by git).

## Command line

Open PowerShell in the project folder. Put quotes around file names that contain spaces or non-English characters.

```powershell
# One file; output goes next to it: song (drumless).mp3
.\.venv\Scripts\python drumless.py "song.mp3"

# A file in another folder
.\.venv\Scripts\python drumless.py "D:\Music\another song.flac"

# Also save the drum track on its own: song (drums).mp3
.\.venv\Scripts\python drumless.py "song.mp3" --keep-drums

# Faster, slightly lower quality
.\.venv\Scripts\python drumless.py "song.mp3" --shifts 1

# A whole folder, saved to output\ as FLAC
.\.venv\Scripts\python drumless.py "D:\Music\album" -o output -f flac
```

| Option | Description |
|---|---|
| `-o, --out-dir` | Output folder (default: next to the input file) |
| `-f, --format` | Output format: mp3/wav/flac/m4a/ogg/opus… (default: same as input) |
| `-m, --model` | `htdemucs_ft` (default, best quality) or `htdemucs` (faster) |
| `--shifts N` | Number of random-shift passes averaged together (default 3; 1 is fastest but slightly lower quality) |
| `--keep-drums` | Also save the isolated drum track as `(drums)` |
| `-d, --device` | `cuda` or `cpu` (default: automatic) |

A warning about `HF_TOKEN` may appear when the program starts. It is harmless and can be ignored.
