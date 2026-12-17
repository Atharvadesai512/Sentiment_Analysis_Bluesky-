"""Shared paths, versioned outputs and deterministic study settings."""
import hashlib
import importlib.metadata as md
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
from datetime import datetime, timezone

R = Path(__file__).resolve().parent
ROOT = R.parent
sys.path.insert(0, str(ROOT / "sentiment"))
if (ROOT / "venv/Lib/site-packages").is_dir() and sys.version_info[:2] == (3, 12):
    sys.path.append(str(ROOT / "venv/Lib/site-packages"))
EXP = R / "experiments"
CONFIG = R / "protocol_config.yaml"
CAVEAT = "Bluesky targets are classifier outputs, not human judgments."
SEED = 42


def sha(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def setup(neural=False):
    import numpy as np
    random.seed(SEED)
    np.random.seed(SEED)
    if neural:
        os.environ.setdefault("TOKENIZERS_PARALLELISM","false")
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG",":4096:8")
        import torch
        torch.manual_seed(SEED)
        torch.set_num_threads(4)
        torch.use_deterministic_algorithms(True, warn_only=True)


def metadata(config: Path = CONFIG) -> dict:
    versions = {}
    for name in "numpy pandas scipy scikit-learn torch transformers chronos-forecasting timestral vaderSentiment matplotlib huggingface-hub".split():
        try:
            versions[name] = md.version(name) or "metadata inaccessible"
        except (md.PackageNotFoundError, PermissionError):
            versions[name] = "unavailable"
    torch=sys.modules.get("torch")
    gpu=None
    if torch is not None and torch.cuda.is_initialized():
        gpu=dict(name=torch.cuda.get_device_name(0),runtime=torch.version.cuda,
                 hardware_capability=torch.cuda.get_device_capability(0),
                 peak_allocated_bytes=torch.cuda.max_memory_allocated(0))
    lock=R/("requirements.cpu.lock" if versions["torch"].endswith("+cpu") else "requirements.lock")
    return dict(git_commit=git("rev-parse", "HEAD"), config_sha256=sha(config), utc=utc(),gpu=gpu,
                packages=versions, lock_sha256=sha(lock),
                python=platform.python_version(), system=platform.platform(),
                cpu=os.getenv("PROCESSOR_IDENTIFIER", platform.processor()), seed=SEED, limitation=CAVEAT)


def manifest(folder: Path, config: Path = CONFIG, **extra):
    """One checksum-bound sidecar for all sibling results, including images."""
    folder.mkdir(parents=True, exist_ok=True)
    files = {p.name: sha(p) for p in sorted(folder.iterdir()) if p.is_file()
             and p.name not in {"manifest.json","progress.json","heartbeat.json"} and p.suffix in {".csv", ".md", ".json", ".png", ".svg"}}
    payload = {**metadata(config), "sha256": files, **extra}
    (folder / "manifest.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    return payload
def export(frame,path,meta,**extra):
    """Keep published rows attributable even after separation from the manifest."""
    keys=("git_commit","config_sha256","seed","limitation","lock_sha256")
    frame.assign(**{k:meta[k] for k in keys},**extra).to_csv(path,index=False)
