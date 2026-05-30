# youtube-obsidian-ingest

Windows-only local tool for turning YouTube videos into structured Obsidian wiki notes.

It adds a button to YouTube video pages, sends the video URL to a local Python service, transcribes audio with local `faster-whisper`, generates a tutorial note with DeepSeek, and writes Markdown into an Obsidian vault.

## Features

- Chrome MV3 extension button on YouTube watch pages.
- Local transcription for videos without captions.
- `yt-dlp` + `ffmpeg` audio extraction.
- `faster-whisper` local speech-to-text.
- DeepSeek-generated tutorial notes using your own schema prompt.
- Writes:
  - transcript files to `raw/`
  - tutorial notes to `wiki/sources/`
  - missing concept pages to `wiki/concepts/`
  - missing entity pages to `wiki/entities/`
  - append-only updates to `wiki/index.md` and `wiki/log.md`
- Default maximum video length: 180 minutes.

## Requirements

- Windows 10/11
- Chrome or a Chromium browser
- Python 3.10+
- Obsidian vault with a schema file, for example `schema/CLAUDE.md`
- A DeepSeek API key
- `ffmpeg` available on `PATH`

`yt-dlp` and `faster-whisper` are installed into the project virtual environment by `setup_windows.ps1`.

## Setup

Clone the repository:

```powershell
git clone https://github.com/ameiy0458/youtube-obsidian-inges.git
cd youtube-obsidian-inges
```

Install Python dependencies:

```powershell
.\setup_windows.ps1
```

Start the local service:

```powershell
.\run_service.ps1
```

Optional: start the service automatically when Windows logs in:

```powershell
.\install_auto_start.ps1
```

To remove auto-start:

```powershell
.\uninstall_auto_start.ps1
```

## Load The Chrome Extension

1. Open `chrome://extensions`.
2. Enable Developer mode.
3. Click **Load unpacked**.
4. Select the `extension/` folder in this repository.
5. Open the extension options page.
6. Fill in:
   - DeepSeek API Key
   - Obsidian vault root
   - `raw` folder
   - `wiki/sources` folder
   - schema path, such as `schema/CLAUDE.md`
   - maximum video minutes, default `180`
7. Click **Save settings**.
8. Click **Check local service**.

## Use

1. Open a YouTube video page.
2. Click **生成 Obsidian 教程**.
3. Watch the progress beside the button:
   - `转录`
   - `逐字稿`
   - `写入笔记`
   - `完成`

## Data And Privacy

- Your DeepSeek API key is stored in Chrome local extension storage.
- Audio is downloaded and transcribed locally.
- Transcript text is sent to DeepSeek to generate the final note.
- This project does not call Claude or OpenAI APIs.
- Markdown files are written directly to the vault path you configure.

## Environment Overrides

The local service resolves tools from `PATH` by default. You can override paths with:

```powershell
$env:YT_DLP_PATH = "C:\path\to\yt-dlp.exe"
$env:FFMPEG_PATH = "C:\path\to\ffmpeg.exe"
$env:DEEPSEEK_API_KEY = "..."
```

## Maintenance Script

Backfill wiki structure for recent existing notes:

```powershell
.\.venv\Scripts\python.exe .\tools\backfill_recent.py --vault-root "C:\Users\YourName\Documents\ObsidianVault" --count 2
```

## License

GPL-3.0. See `LICENSE`.
