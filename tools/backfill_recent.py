from __future__ import annotations

import argparse
import getpass
import importlib.util
import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SERVER_PATH = PROJECT_ROOT / "local_service" / "server.py"


def load_server_module():
    spec = importlib.util.spec_from_file_location("yt_obsidian_server", SERVER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load server module: {SERVER_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill concepts/entities/index/log for recent source notes.")
    parser.add_argument("--vault-root", required=True, help="Obsidian vault root path.")
    parser.add_argument("--count", type=int, default=2, help="Number of recent source notes to backfill.")
    parser.add_argument("--sources-dir", default="wiki/sources", help="Sources folder relative to the vault root.")
    args = parser.parse_args()

    server = load_server_module()
    api_key = os.environ.get("DEEPSEEK_API_KEY") or getpass.getpass("DeepSeek API Key: ").strip()
    if not api_key:
        raise RuntimeError("DeepSeek API Key is required.")

    vault_root = Path(args.vault_root)
    sources_dir = server.resolve_child(vault_root, args.sources_dir)
    note_paths = sorted(
        [path for path in sources_dir.glob("*.md") if path.is_file()],
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )[: args.count]

    if not note_paths:
        print(f"No markdown files found in {sources_dir}")
        return

    for note_path in note_paths:
        note = note_path.read_text(encoding="utf-8")
        result = server.update_wiki_structure(
            api_key=api_key,
            vault_root=vault_root,
            note=note,
            note_path=note_path,
            raw_path=Path("historical-backfill"),
            metadata={"title": note_path.stem},
        )
        print(f"Backfilled: {note_path.name}")
        print(f"  Wikilinks: {len(result['wikilinks'])}")
        print(f"  Created pages: {len(result['createdPages'])}")


if __name__ == "__main__":
    main()
