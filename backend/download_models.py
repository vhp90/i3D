from __future__ import annotations

import argparse
from pathlib import Path
import json
import os

from huggingface_hub import snapshot_download

from .version import MODEL_DOWNLOAD_GROUPS, MODEL_REVISIONS


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download pinned model snapshots for the backend image.")
    parser.add_argument(
        "--model",
        choices=tuple(MODEL_REVISIONS.keys()),
        help="Download only a single named model.",
    )
    parser.add_argument(
        "--group",
        type=int,
        help="Download only a single predefined group for the selected model.",
    )
    parser.add_argument(
        "--pattern",
        action="append",
        default=None,
        help="Restrict the download to one or more Hugging Face allow_patterns values.",
    )
    return parser.parse_args()


def _load_manifest(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_manifest(path: Path, manifest: dict[str, dict[str, str]]) -> None:
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def _download_model(name: str, model_root: Path, allow_patterns: list[str] | None = None) -> dict[str, str]:
    metadata = MODEL_REVISIONS[name]
    target_dir = model_root / metadata["target_dir"]
    target_dir.mkdir(parents=True, exist_ok=True)
    snapshot_download(
        repo_id=metadata["repo_id"],
        revision=metadata["revision"],
        local_dir=str(target_dir),
        local_dir_use_symlinks=False,
        allow_patterns=allow_patterns,
    )
    return {
        "repo_id": metadata["repo_id"],
        "revision": metadata["revision"],
        "path": str(target_dir),
    }


def main() -> None:
    args = parse_args()
    model_root = Path(os.getenv("MODEL_ROOT", "/opt/models"))
    model_root.mkdir(parents=True, exist_ok=True)
    manifest_path = model_root / "revisions.json"
    revision_manifest = _load_manifest(manifest_path)

    if args.model:
        allow_patterns = args.pattern
        if args.group is not None:
            allow_patterns = MODEL_DOWNLOAD_GROUPS[args.model][args.group]
        revision_manifest[args.model] = _download_model(args.model, model_root, allow_patterns)
        _save_manifest(manifest_path, revision_manifest)
        return

    for name in MODEL_REVISIONS:
        revision_manifest[name] = _download_model(name, model_root)

    _save_manifest(manifest_path, revision_manifest)


if __name__ == "__main__":
    main()
