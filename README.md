# Drumless

Remove the drums from any song and get a drumless version back.

**How it works:** [Demucs](https://github.com/facebookresearch/demucs) (`htdemucs_ft`) separates out the drum track, which is then subtracted from the original mix. Separation always runs with 3 random-shift passes averaged together (`shifts=3`) for fewer artifacts and less drum bleed. Audio is read and written through a bundled ffmpeg (`imageio-ffmpeg`), so there is nothing else to install.

**Supported formats:** mp3, wav, flac, m4a/aac, ogg, opus, wma, aiff, and the audio track of mp4/webm/mkv.

Everything except the drums is left as it was: length, tempo, pitch, sample rate, channels, level, tags and cover art.

## Getting started (Windows)

1. Get the code: **Code → Download ZIP** on GitHub and extract it, or `git clone https://github.com/k0828aoc/Drumless.git`.
2. Double-click **`Drumless.bat`**.

That's it. Nothing needs to be installed beforehand, not even Python.

**The first launch sets everything up** in a console window: it downloads about 3 GB and takes several minutes, then opens the app. After that, `Drumless.bat` opens the app straight away. The installed app takes about 4 GB of disk space.

- It uses your NVIDIA GPU if you have one (much faster); otherwise it runs on the CPU.
- Everything is installed inside the project folder (`.tools\` and `.venv\`), so deleting the folder removes almost all of it. The one exception is the separation model (about 80 MB), which is saved in the Hugging Face cache in your user folder (`%USERPROFILE%\.cache\huggingface`).
- If an update changes `requirements.txt`, the next launch installs what's missing.

## GUI (drag and drop)

Double-click **`Drumless.bat`** to open the app, then:

1. Drag music files or whole folders onto the area at the top of the window (or click it to choose files). They appear in the list as **Ready**.
2. Press **Start**. The output folder and format are read when you press Start, so you can still change them after adding files.
3. When a file is done, double-click it to show the output in File Explorer. Select items and press **Remove** (or the Delete key) to take them off the list.

- **Output folder:** defaults to `Output\` in the project folder. Use **Change…** to pick another, **Default** to switch back, and **Open** to open it.
- **File names:** `[drumless] <original name>`. With **Also save the drum track** ticked, you also get `[drums] <original name>`.
- **Output format:** same as the original by default, or MP3 / FLAC / WAV / M4A.
- **Language:** English or 中文, from the menu in the top-right corner (English by default).
- Settings are remembered between sessions (in `settings.json`, which is not tracked by git).

## Command line

Run `Drumless.bat` once first so everything is installed. Then open PowerShell in the project folder. Put quotes around file names that contain spaces or non-English characters.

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
