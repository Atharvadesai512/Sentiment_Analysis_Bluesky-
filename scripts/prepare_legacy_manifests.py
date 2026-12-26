"""Resolve local paths for archived experiments without overwriting original manifests."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    for study in ("frozen_dual_sentiment", "timestral_fresh_period"):
        folder = ROOT / "research" / study
        dest = folder / "frozen_manifest.json"
        if dest.exists():
            print(f"{study}: keeping existing local manifest")
            continue
        spec = json.loads((folder / "portable_manifest.json").read_text(encoding="utf8"))
        spec["file_sha256"] = {
            str(ROOT / Path(name).expanduser()): digest
            for name, digest in spec["file_sha256"].items()
        }
        with dest.open("x", encoding="utf8") as stream:
            json.dump(spec, stream, indent=2)
        print(f"{study}: prepared local paths. Model files and private samples are still required.")


if __name__ == "__main__":
    main()
