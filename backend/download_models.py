from __future__ import annotations

from pathlib import Path
import json
import os

from huggingface_hub import snapshot_download

from .version import MODEL_REVISIONS


def main() -> None:
    model_root = Path(os.getenv("MODEL_ROOT", "/opt/models"))
    model_root.mkdir(parents=True, exist_ok=True)
    revision_manifest: dict[str, dict[str, str]] = {}

    for name, metadata in MODEL_REVISIONS.items():
        target_dir = model_root / metadata["target_dir"]
        target_dir.mkdir(parents=True, exist_ok=True)
        snapshot_download(
            repo_id=metadata["repo_id"],
            revision=metadata["revision"],
            local_dir=str(target_dir),
            local_dir_use_symlinks=False,
        )
        revision_manifest[name] = {
            "repo_id": metadata["repo_id"],
            "revision": metadata["revision"],
            "path": str(target_dir),
        }

    (model_root / "revisions.json").write_text(
        json.dumps(revision_manifest, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
