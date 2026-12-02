"""Install the pinned official Qwen weights locally; never uploads source data."""

import hashlib
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1] / ".local" / "translation"
MODEL = "Qwen3-4B-Q4_K_M.gguf"
REVISION = "bc640142c66e1fdd12af0bd68f40445458f3869b"
SHA256 = "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5"
URL = f"https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/{REVISION}/{MODEL}"


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    destination = ROOT / MODEL
    if destination.exists():
        if digest(destination) != SHA256:
            raise ValueError("Existing model checksum does not match; no file was overwritten")
        print("Local translation model already installed and verified.")
        return
    temporary = destination.with_suffix(".partial")
    with requests.get(URL, stream=True, timeout=(15, 60)) as response:
        response.raise_for_status()
        with temporary.open("wb") as handle:
            for chunk in response.iter_content(8 * 1024 * 1024):
                handle.write(chunk)
    if digest(temporary) != SHA256:
        raise ValueError("Downloaded model checksum does not match")
    temporary.rename(destination)
    destination.with_suffix(".json").write_text(json.dumps({
        "repo": "Qwen/Qwen3-4B-GGUF", "revision": REVISION, "filename": MODEL,
        "sha256": SHA256, "size": destination.stat().st_size,
    }, indent=2), encoding="utf-8")
    print("Local translation model installed and checksum verified.")


if __name__ == "__main__":
    main()
