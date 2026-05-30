from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable


HOST = "127.0.0.1"
PORT = 8765
DEFAULT_VAULT_ROOT = Path.home() / "Documents" / "ObsidianVault"
DEFAULT_RAW_DIR = Path("raw")
DEFAULT_SOURCES_DIR = Path("wiki") / "sources"
DEFAULT_SCHEMA_PATH = Path("schema") / "CLAUDE.md"
DEFAULT_MODEL = "small"
DEFAULT_MAX_MINUTES = 180
DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"

JOBS: dict[str, dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()


def resolve_executable(name: str, env_name: str) -> Path:
    configured = os.environ.get(env_name)
    if configured:
        return Path(configured)
    found = shutil.which(name)
    return Path(found) if found else Path(name)


YT_DLP = resolve_executable("yt-dlp", "YT_DLP_PATH")
FFMPEG = resolve_executable("ffmpeg", "FFMPEG_PATH")


def json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict[str, Any]) -> None:
    body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
    handler.end_headers()
    handler.wfile.write(body)


def read_json(handler: BaseHTTPRequestHandler) -> dict[str, Any]:
    length = int(handler.headers.get("Content-Length", "0"))
    raw = handler.rfile.read(length).decode("utf-8")
    return json.loads(raw or "{}")


def set_job(job_id: str, **updates: Any) -> None:
    with JOBS_LOCK:
        job = JOBS.setdefault(job_id, {})
        job.update(updates)
        job["updatedAt"] = dt.datetime.now().isoformat(timespec="seconds")


def get_job(job_id: str) -> dict[str, Any] | None:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        return dict(job) if job else None


def start_youtube_job(payload: dict[str, Any]) -> dict[str, Any]:
    job_id = uuid.uuid4().hex
    set_job(job_id, jobId=job_id, status="running", stage="queued", percent=1, message="转录")

    def progress(stage: str, percent: int, message: str) -> None:
        set_job(job_id, stage=stage, percent=percent, message=message)

    def worker() -> None:
        try:
            result = process_youtube(payload, progress=progress)
            set_job(job_id, status="done", stage="done", percent=100, message="完成", result=result)
        except Exception as exc:
            traceback.print_exc()
            set_job(
                job_id,
                status="error",
                stage="error",
                percent=100,
                message=str(exc),
                error=str(exc),
                errorType=exc.__class__.__name__,
            )

    threading.Thread(target=worker, name=f"youtube-job-{job_id}", daemon=True).start()
    return get_job(job_id) or {"jobId": job_id, "status": "running"}


def run_command(args: list[str], timeout: int | None = None) -> subprocess.CompletedProcess[str]:
    kwargs: dict[str, Any] = {}
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = 0
        kwargs["startupinfo"] = startupinfo
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

    return subprocess.run(
        args,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        **kwargs,
    )


def safe_filename(value: str, fallback: str = "youtube-video") -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", value).strip()
    cleaned = re.sub(r"\s+", " ", cleaned).rstrip(". ")
    return cleaned[:120] or fallback


def unique_path(folder: Path, stem: str, suffix: str = ".md") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    candidate = folder / f"{stem}{suffix}"
    if not candidate.exists():
        return candidate
    date = dt.date.today().isoformat()
    candidate = folder / f"{stem}-{date}{suffix}"
    if not candidate.exists():
        return candidate
    index = 2
    while True:
        candidate = folder / f"{stem}-{date}-{index}{suffix}"
        if not candidate.exists():
            return candidate
        index += 1


def resolve_child(root: Path, child: str | Path) -> Path:
    child_path = Path(child)
    return child_path if child_path.is_absolute() else root / child_path


def get_video_metadata(url: str) -> dict[str, Any]:
    result = run_command([str(YT_DLP), "--dump-json", "--no-playlist", url], timeout=90)
    return json.loads(result.stdout)


def download_audio(url: str, work_dir: Path) -> Path:
    output_template = str(work_dir / "audio.%(ext)s")
    args = [
        str(YT_DLP),
        "--no-playlist",
        "--extract-audio",
        "--audio-format",
        "wav",
        "--audio-quality",
        "0",
        "-o",
        output_template,
        url,
    ]
    if FFMPEG.exists():
        args[7:7] = ["--ffmpeg-location", str(FFMPEG.parent)]
    run_command(args, timeout=3600)

    matches = sorted(work_dir.glob("audio.*"))
    wav_matches = [path for path in matches if path.suffix.lower() == ".wav"]
    if wav_matches:
        return wav_matches[0]
    if matches:
        return matches[0]
    raise RuntimeError("Audio download finished but no audio file was found.")


def transcribe_audio(audio_path: Path, model_name: str, output_language: str) -> tuple[str, list[dict[str, Any]]]:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    language = output_language if output_language in {"en"} else None
    segments_iter, info = model.transcribe(
        str(audio_path),
        language=language,
        vad_filter=True,
        beam_size=5,
    )

    segments: list[dict[str, Any]] = []
    lines: list[str] = []
    for segment in segments_iter:
        item = {"start": float(segment.start), "end": float(segment.end), "text": segment.text.strip()}
        segments.append(item)
        lines.append(f"[{format_time(segment.start)} -> {format_time(segment.end)}] {item['text']}")

    transcript = "\n".join(lines).strip()
    if not transcript:
        raise RuntimeError(f"Whisper returned an empty transcript. Detected language: {info.language}")
    return transcript, segments


def format_time(seconds: float) -> str:
    total = int(seconds)
    hours = total // 3600
    minutes = (total % 3600) // 60
    secs = total % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"


def escape_yaml(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def write_raw_transcript(path: Path, metadata: dict[str, Any], transcript: str) -> None:
    created = dt.date.today().isoformat()
    title = metadata.get("title") or "Untitled YouTube Video"
    url = metadata.get("webpage_url") or metadata.get("original_url") or ""
    channel = metadata.get("channel") or metadata.get("uploader") or ""
    duration = metadata.get("duration") or 0
    content = f"""---
type: raw_transcript
source_platform: YouTube
title: "{escape_yaml(str(title))}"
channel: "{escape_yaml(str(channel))}"
url: "{escape_yaml(str(url))}"
duration_seconds: {int(duration or 0)}
created: {created}
---

# {title}

- Source: {url}
- Channel: {channel}
- Duration: {format_time(float(duration or 0))}
- Created: {created}

## Transcript

{transcript}
"""
    path.write_text(content, encoding="utf-8")


def call_deepseek(api_key: str, messages: list[dict[str, str]], temperature: float, timeout: int) -> str:
    if not api_key:
        raise RuntimeError("DeepSeek API key is missing. Save it in extension options or set DEEPSEEK_API_KEY.")

    payload = {"model": "deepseek-chat", "messages": messages, "temperature": temperature, "stream": False}
    request = urllib.request.Request(
        DEEPSEEK_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"DeepSeek API error {exc.code}: {body}") from exc

    choices = result.get("choices") or []
    if not choices:
        raise RuntimeError(f"DeepSeek returned no choices: {result}")
    content = choices[0].get("message", {}).get("content", "").strip()
    if not content:
        raise RuntimeError(f"DeepSeek returned empty content: {result}")
    return strip_markdown_fence(content)


def generate_note(
    api_key: str,
    schema_text: str,
    metadata: dict[str, Any],
    transcript: str,
    raw_path: Path,
    output_language: str,
) -> str:
    title = metadata.get("title") or "Untitled YouTube Video"
    url = metadata.get("webpage_url") or metadata.get("original_url") or ""
    channel = metadata.get("channel") or metadata.get("uploader") or ""
    created = dt.date.today().isoformat()
    prompt = f"""
把 YouTube 视频逐字稿整理成 Obsidian 教程笔记。

规则：
1. 不调用、不提及 Claude。CLAUDE.md 只是知识库写作规范。
2. 输出语言：{output_language}。如果是 zh，输出中文教程笔记。
3. 固定按“教程类 Tutorial”处理。
4. 必须生成 YAML frontmatter。
5. 保留代码块、命令、参数配置、软件界面按钮名称、关键时间戳。
6. 如果发现教程步骤有明显逻辑断层，插入“🚨 AI 诊断预警：疑似步骤缺失”区块。
7. 使用 Obsidian 双链 [[概念名]] 标注重要工具、概念、实体。
8. 在底部加入“原始资料”小节，链接 raw 文件路径和 YouTube URL。
9. 只输出最终 Markdown，不要解释。

视频信息：
- 标题：{title}
- 频道/作者：{channel}
- 链接：{url}
- 原始逐字稿文件：{raw_path}
- 生成日期：{created}

CLAUDE.md 规范：
```markdown
{schema_text}
```

逐字稿：
```text
{transcript}
```
""".strip()
    return call_deepseek(
        api_key,
        [
            {"role": "system", "content": "你是严谨的个人知识库管理员，擅长把视频逐字稿重构成可复现的中文教程笔记。"},
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
        timeout=240,
    )


def strip_markdown_fence(content: str) -> str:
    match = re.fullmatch(r"```(?:markdown|md|json)?\s*(.*?)\s*```", content, flags=re.DOTALL | re.IGNORECASE)
    return match.group(1).strip() if match else content


def extract_wikilinks(markdown: str) -> list[str]:
    links: list[str] = []
    seen: set[str] = set()
    placeholders = {"工具名/实体名", "相关概念", "概念名", "人物/公司/产品名"}
    for raw in re.findall(r"\[\[([^\]]+)\]\]", markdown):
        name = raw.split("|", 1)[0].split("#", 1)[0].strip()
        if not name or "/" in name or "\\" in name or name in placeholders:
            continue
        if name not in seen:
            seen.add(name)
            links.append(name)
    return links[:30]


def classify_wikilinks(api_key: str, note: str, links: list[str]) -> list[dict[str, str]]:
    if not links:
        return []

    prompt = f"""
根据下面的 Obsidian 教程笔记，把双链条目分类为 concept 或 entity。

分类规则：
- concept：理论、方法、流程、技术概念、能力、模式。
- entity：人物、公司、产品、工具、软件、平台、库、服务。

只输出 JSON，不要解释。格式：
{{"items":[{{"name":"条目名","type":"concept","summary":"一句话说明"}}]}}

双链条目：
{json.dumps(links, ensure_ascii=False)}

教程笔记：
```markdown
{note[:12000]}
```
""".strip()
    try:
        content = call_deepseek(
            api_key,
            [
                {"role": "system", "content": "你是 Obsidian 个人知识库管理员，只输出可解析 JSON。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            timeout=120,
        )
        items = json.loads(content).get("items", [])
    except Exception:
        items = [{"name": link, "type": "concept", "summary": "从教程笔记中提取的相关概念。"} for link in links]

    normalized: list[dict[str, str]] = []
    known = set(links)
    for item in items:
        name = str(item.get("name") or "").strip()
        if name not in known:
            continue
        kind = str(item.get("type") or "concept").strip().lower()
        if kind not in {"concept", "entity"}:
            kind = "concept"
        summary = str(item.get("summary") or "从教程笔记中提取的相关条目。").strip()
        normalized.append({"name": name, "type": kind, "summary": summary})
    return normalized


def write_knowledge_page(folder: Path, item: dict[str, str], source_title: str, source_note_path: Path) -> Path | None:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{safe_filename(item['name'], 'untitled')}.md"
    if path.exists():
        return None

    created = dt.date.today().isoformat()
    page_type = "概念" if item["type"] == "concept" else "实体"
    content = f"""---
type: {page_type}
title: "{escape_yaml(item['name'])}"
created: {created}
source: "[[{escape_yaml(source_note_path.stem)}]]"
---

# {item['name']}

{item['summary']}

## 关联来源

- [[{source_note_path.stem}]] - {source_title}
"""
    path.write_text(content, encoding="utf-8")
    return path


def append_unique_line(path: Path, heading: str, line: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = path.read_text(encoding="utf-8") if path.exists() else f"# {heading}\n"
    if line in content:
        return
    if not content.endswith("\n"):
        content += "\n"
    path.write_text(content + line + "\n", encoding="utf-8")


def update_wiki_structure(
    api_key: str,
    vault_root: Path,
    note: str,
    note_path: Path,
    raw_path: Path,
    metadata: dict[str, Any],
) -> dict[str, Any]:
    wiki_root = vault_root / "wiki"
    concepts_dir = wiki_root / "concepts"
    entities_dir = wiki_root / "entities"
    title = str(metadata.get("title") or note_path.stem)
    links = extract_wikilinks(note)
    items = classify_wikilinks(api_key, note, links)

    created_pages: list[str] = []
    for item in items:
        target_dir = concepts_dir if item["type"] == "concept" else entities_dir
        created = write_knowledge_page(target_dir, item, title, note_path)
        if created:
            created_pages.append(str(created))

    index_path = wiki_root / "index.md"
    append_unique_line(index_path, "知识库索引", f"- [[{note_path.stem}]] - 教程来源：YouTube")
    for item in items:
        folder = "concepts" if item["type"] == "concept" else "entities"
        append_unique_line(index_path, "知识库索引", f"- [[{item['name']}]] - {folder}")

    log_path = wiki_root / "log.md"
    created_at = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    append_unique_line(
        log_path,
        "操作日志",
        f"- {created_at} 摄入 YouTube 教程：[[{note_path.stem}]]；raw：{raw_path.name}；新增条目：{len(created_pages)}",
    )
    return {"wikilinks": links, "classifiedItems": items, "createdPages": created_pages}


def process_youtube(payload: dict[str, Any], progress: Callable[[str, int, str], None] | None = None) -> dict[str, Any]:
    def report(stage: str, percent: int, message: str) -> None:
        if progress:
            progress(stage, percent, message)

    url = str(payload.get("url") or "").strip()
    if not url:
        raise ValueError("Missing url.")

    report("transcribe", 5, "转录")
    max_minutes = int(payload.get("maxMinutes") or DEFAULT_MAX_MINUTES)
    model_name = str(payload.get("whisperModel") or DEFAULT_MODEL).strip() or DEFAULT_MODEL
    output_language = str(payload.get("outputLanguage") or "zh").strip() or "zh"
    api_key = str(payload.get("deepseekApiKey") or os.environ.get("DEEPSEEK_API_KEY") or "").strip()

    vault_root = Path(payload.get("vaultRoot") or DEFAULT_VAULT_ROOT)
    raw_dir = resolve_child(vault_root, payload.get("rawDir") or DEFAULT_RAW_DIR)
    sources_dir = resolve_child(vault_root, payload.get("sourcesDir") or DEFAULT_SOURCES_DIR)
    schema_path = resolve_child(vault_root, payload.get("schemaPath") or DEFAULT_SCHEMA_PATH)
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")

    report("transcribe", 10, "转录")
    metadata = get_video_metadata(url)
    duration = float(metadata.get("duration") or 0)
    if duration and duration > max_minutes * 60:
        raise RuntimeError(f"Video is {format_time(duration)}, longer than the limit of {max_minutes} minutes.")

    title = str(metadata.get("title") or "Untitled YouTube Video")
    stem = safe_filename(title)
    raw_path = unique_path(raw_dir, stem)
    note_path = unique_path(sources_dir, stem)

    with tempfile.TemporaryDirectory(prefix="yt_obsidian_") as temp:
        temp_dir = Path(temp)
        report("transcribe", 20, "转录")
        audio_path = download_audio(url, temp_dir)
        report("transcribe", 45, "转录")
        transcript, segments = transcribe_audio(audio_path, model_name, output_language)

    report("raw", 70, "逐字稿")
    write_raw_transcript(raw_path, metadata, transcript)
    report("note", 78, "写入笔记")
    schema_text = schema_path.read_text(encoding="utf-8")
    note = generate_note(api_key, schema_text, metadata, transcript, raw_path, output_language)
    report("note", 95, "写入笔记")
    note_path.write_text(note + "\n", encoding="utf-8")
    wiki_result = update_wiki_structure(api_key, vault_root, note, note_path, raw_path, metadata)

    return {
        "status": "ok",
        "rawPath": str(raw_path),
        "notePath": str(note_path),
        "title": title,
        "segmentCount": len(segments),
        "wikilinks": wiki_result["wikilinks"],
        "createdPages": wiki_result["createdPages"],
    }


def health() -> dict[str, Any]:
    try:
        import faster_whisper

        faster_whisper_status = {"installed": True, "version": getattr(faster_whisper, "__version__", None)}
    except Exception:
        faster_whisper_status = {"installed": False, "version": None}

    model_cache = Path.home() / ".cache" / "huggingface" / "hub" / "models--Systran--faster-whisper-small"
    return {
        "status": "ok",
        "service": f"http://{HOST}:{PORT}",
        "ytDlp": {"path": str(YT_DLP), "exists": YT_DLP.exists() or shutil.which(str(YT_DLP)) is not None},
        "ffmpeg": {"path": str(FFMPEG), "exists": FFMPEG.exists() or shutil.which(str(FFMPEG)) is not None},
        "fasterWhisper": faster_whisper_status,
        "modelCache": {"path": str(model_cache), "exists": model_cache.exists()},
        "deepseekApiKey": {"presentInEnv": bool(os.environ.get("DEEPSEEK_API_KEY"))},
        "vaultRoot": str(DEFAULT_VAULT_ROOT),
        "maxVideoMinutes": DEFAULT_MAX_MINUTES,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "YouTubeObsidianService/0.2"

    def log_message(self, format: str, *args: Any) -> None:
        print(f"[{dt.datetime.now().isoformat(timespec='seconds')}] {format % args}")

    def do_OPTIONS(self) -> None:
        json_response(self, 200, {"status": "ok"})

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/health":
            json_response(self, 200, health())
            return
        if parsed.path == "/process-youtube/status":
            query = urllib.parse.parse_qs(parsed.query)
            job_id = (query.get("jobId") or [""])[0]
            job = get_job(job_id)
            if not job:
                json_response(self, 404, {"status": "error", "error": "Job not found."})
                return
            json_response(self, 200, job)
            return
        json_response(self, 404, {"status": "error", "error": "Not found."})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            if path == "/process-youtube/start":
                json_response(self, 202, start_youtube_job(read_json(self)))
                return
            if path == "/process-youtube":
                json_response(self, 200, process_youtube(read_json(self)))
                return
            json_response(self, 404, {"status": "error", "error": "Not found."})
        except Exception as exc:
            traceback.print_exc()
            json_response(self, 500, {"status": "error", "error": str(exc), "type": exc.__class__.__name__})


def main() -> None:
    print(f"Starting YouTube to Obsidian service at http://{HOST}:{PORT}")
    print(f"Using yt-dlp: {YT_DLP}")
    print(f"Using ffmpeg: {FFMPEG}")
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping service.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
