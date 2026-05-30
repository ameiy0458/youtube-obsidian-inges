# youtube-obsidian-ingest

把 YouTube 视频一键转成 Obsidian 结构化知识库笔记的 Windows 本地工具。

这个项目适合想把视频课程、技术教程、访谈内容沉淀进 Obsidian 的用户。它可以处理没有字幕的 YouTube 视频：本地下载音频、本地 Whisper 转录，再调用 DeepSeek 按你的知识库规范整理成 Markdown 笔记，最后直接写入 Obsidian vault。

## 项目能做什么

- 在 YouTube 视频页添加 **生成 Obsidian 教程** 按钮。
- 无字幕视频也能转录。
- 使用本地 `faster-whisper` 做语音转文字。
- 使用 `yt-dlp` 和 `ffmpeg` 提取音频。
- 使用你自己的 DeepSeek API Key 生成教程笔记。
- 按你的 `schema/CLAUDE.md` 或类似规范整理输出。
- 自动写入 Obsidian 知识库结构：
  - `raw/`：原始逐字稿
  - `wiki/sources/`：教程笔记
  - `wiki/concepts/`：概念页面
  - `wiki/entities/`：实体页面
  - `wiki/index.md`：索引追加
  - `wiki/log.md`：操作日志追加
- 默认支持最长 `180` 分钟视频。

## 适用场景

- 把 YouTube 教程整理成可复现的操作手册。
- 把没有字幕的视频转成中文 Obsidian 笔记。
- 建立自己的视频学习知识库。
- 将视频里的工具、概念、产品、人名等自动转成 Obsidian 双链页面。

## 工作原理

```text
YouTube 视频页
→ Chrome 扩展按钮
→ 本地 Python 服务
→ yt-dlp 下载音频
→ ffmpeg 转换音频
→ faster-whisper 本地转录
→ raw/ 保存逐字稿
→ DeepSeek 生成教程笔记
→ wiki/sources 写入笔记
→ wiki/concepts 和 wiki/entities 补齐双链页面
```

音频转录在本地完成；DeepSeek 只接收转录文本和你的写作规范，用来生成最终笔记。

## 系统要求

- Windows 10/11
- Chrome
- Obsidian vault
- DeepSeek API Key
- Python 3.10+
- ffmpeg

如果你使用一键安装脚本，它会自动检查/安装 Python、ffmpeg、Python 依赖，并注册后台服务。

## 一键安装

克隆仓库：

```powershell
git clone https://github.com/ameiy0458/youtube-obsidian-inges.git
cd youtube-obsidian-inges
```

运行：

```powershell
.\install_easy.ps1
```

这个脚本会：

- 检查或安装 Python
- 检查或安装 ffmpeg
- 创建 `.venv`
- 安装 `faster-whisper` 和 `yt-dlp`
- 注册 Windows 登录后自动启动的本地服务
- 在桌面创建 `YouTube Obsidian Ingest` 快捷方式

由于本扩展没有上架 Chrome 商店，脚本不能永久静默安装扩展到普通 Chrome。桌面快捷方式会用 `--load-extension` 参数启动 Chrome，并自动加载本地扩展。

## 配置插件

打开桌面快捷方式：

```text
YouTube Obsidian Ingest
```

进入扩展选项页，填写：

- DeepSeek API Key
- Obsidian vault 根目录，例如：
  ```text
  C:\Users\YourName\Documents\ObsidianVault
  ```
- 原始逐字稿目录，默认：
  ```text
  raw
  ```
- 教程笔记目录，默认：
  ```text
  wiki\sources
  ```
- 规范文件路径，默认：
  ```text
  schema\CLAUDE.md
  ```
- 最大视频分钟数，默认：
  ```text
  180
  ```

然后点击：

```text
Save settings
Check local service
```

看到 `status: ok` 就说明本地服务正常。

## 使用方法

1. 用桌面快捷方式打开 Chrome。
2. 打开一个 YouTube 视频。
3. 点击视频下方的 **生成 Obsidian 教程**。
4. 等待进度：
   - `转录`
   - `逐字稿`
   - `写入笔记`
   - `完成`

完成后，到你的 Obsidian vault 查看：

```text
raw/
wiki/sources/
wiki/concepts/
wiki/entities/
wiki/index.md
wiki/log.md
```

## 手动安装

如果不想使用一键脚本：

```powershell
.\setup_windows.ps1
.\run_service.ps1
```

如果希望本地服务随 Windows 登录自动启动：

```powershell
.\install_auto_start.ps1
```

取消自动启动：

```powershell
.\uninstall_auto_start.ps1
```

手动加载扩展：

1. 打开 `chrome://extensions`
2. 开启开发者模式
3. 点击 **加载已解压的扩展程序**
4. 选择本仓库里的 `extension/` 文件夹

## 维护脚本

如果你已经有 `wiki/sources/` 笔记，但之前没有生成 concepts/entities，可以补录：

```powershell
.\.venv\Scripts\python.exe .\tools\backfill_recent.py --vault-root "C:\Users\YourName\Documents\ObsidianVault" --count 2
```

## 环境变量

默认会从 `PATH` 查找 `yt-dlp` 和 `ffmpeg`。你也可以手动指定：

```powershell
$env:YT_DLP_PATH = "C:\path\to\yt-dlp.exe"
$env:FFMPEG_PATH = "C:\path\to\ffmpeg.exe"
$env:DEEPSEEK_API_KEY = "..."
```

## 隐私说明

- DeepSeek API Key 保存在 Chrome 扩展本地存储中。
- 音频下载和 Whisper 转录在本机完成。
- 逐字稿文本会发送给 DeepSeek，用于生成最终笔记。
- 本项目不会调用 Claude API。
- 本项目不会调用 OpenAI API。
- Markdown 文件会直接写入你配置的 Obsidian vault 路径。

## 当前限制

- 第一版仅支持 Windows。
- 未上架 Chrome 商店，因此推荐通过桌面快捷方式加载扩展。
- 长视频可能需要较长时间，取决于电脑性能和 Whisper 模型大小。
- 公开使用时，每个用户需要填写自己的 DeepSeek API Key。

## 路线图

- [ ] 更完整的安装器
- [ ] 自动检测 Chrome 扩展加载状态
- [ ] 长视频分段总结与合并
- [ ] 更细的进度显示
- [ ] macOS 支持
- [ ] 更完善的错误诊断页面

## Codex Skill

本仓库包含一个 Codex Skill：

```text
skill/youtube-obsidian-ingest/SKILL.md
```

它用于帮助 Codex 安装、配置、调试或二次开发这个工具。

## 许可证

GPL-3.0。详见 `LICENSE`。
