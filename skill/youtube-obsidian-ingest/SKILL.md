---
name: youtube-obsidian-ingest
description: Install, configure, debug, or extend the youtube-obsidian-ingest Windows tool that turns YouTube videos into Obsidian wiki notes using a Chrome extension, local faster-whisper transcription, DeepSeek, and direct vault file writes.
---

# YouTube Obsidian Ingest

Use this skill when helping with the `youtube-obsidian-ingest` project: a Windows-only Chrome extension plus local Python service for turning YouTube videos into structured Obsidian notes.

## Quick Workflow

1. Inspect the repo root first. Expected folders are `extension/`, `local_service/`, `tools/`, and `skill/youtube-obsidian-ingest/`.
2. For setup issues, prefer `.\install_easy.ps1` first. It checks/installs Python and ffmpeg, installs Python dependencies, registers auto-start, and creates a Chrome shortcut with the local extension enabled.
3. For local service issues, run or inspect:
   - `.\install_easy.ps1`
   - `.\setup_windows.ps1`
   - `.\run_service.ps1`
   - `Invoke-RestMethod http://127.0.0.1:8765/health`
4. For extension issues, check `extension/manifest.json`, `extension/content.js`, and `extension/options.js`.
5. For note quality issues, inspect the user's schema file, usually `schema/CLAUDE.md`, and the generated Markdown in `wiki/sources/`.
6. For wiki maintenance issues, inspect `wiki/concepts/`, `wiki/entities/`, `wiki/index.md`, and `wiki/log.md`.

## Architecture

- Chrome extension injects a YouTube page button and stores user config in Chrome local storage.
- Local service listens on `http://127.0.0.1:8765`.
- `yt-dlp` downloads audio and `ffmpeg` helps convert it.
- `faster-whisper` transcribes audio locally.
- DeepSeek converts the transcript into a tutorial note using the configured schema file.
- The service writes raw transcripts, source notes, concept pages, entity pages, index entries, and log entries into the configured Obsidian vault.

## Common Fixes

- If a video is rejected as too long, check `maxVideoMinutes` in the extension settings and `DEFAULT_MAX_MINUTES` in `local_service/server.py`.
- If the button does not appear, reload the unpacked extension at `chrome://extensions` and refresh the YouTube page.
- If the user does not want to load the extension manually, use the desktop shortcut created by `install_easy.ps1`; it launches Chrome with `--load-extension`.
- If the service is unavailable, start `.\run_service.ps1` and check `/health`.
- If `yt-dlp` or `ffmpeg` is missing, install them or set `YT_DLP_PATH` / `FFMPEG_PATH`.
- If notes are not written, verify the vault root, `rawDir`, `sourcesDir`, and `schemaPath` settings.
- If concepts/entities are missing, confirm the generated source note contains `[[wikilinks]]`.

## Guardrails

- Do not add API keys, vault content, downloaded audio, transcripts, or generated private notes to git.
- Keep Windows support explicit unless cross-platform scripts are actually implemented.
- Preserve the local-first design: audio transcription is local; DeepSeek only receives transcript text for note generation.
- Do not overwrite existing concept/entity pages; create missing pages only.
