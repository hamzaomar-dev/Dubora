"""Translate a legally obtained SRT into the addon's local cache."""
import argparse
import os
from pathlib import Path
import tempfile
import httpx
from modules.srt_utils import parse_srt, replace_text, assert_integrity, build_srt
from stremio_addon.app import key, ROOT

def translate_srt(content, gateway, client=None):
    blocks = parse_srt(content)
    if not blocks:
        raise ValueError("Empty SRT")
    translations = {b.index: "" for b in blocks if not b.text.strip()}
    batch = []
    chars = 0
    def send(items, http):
        response = http.post(gateway.rstrip("/") + "/v1/translate",
                             json={"items": items})
        response.raise_for_status()
        result = response.json()["items"]
        expected = {item["id"] for item in items}
        actual = {item["id"]: item["translation"] for item in result}
        if set(actual) != expected or len(result) != len(expected):
            raise ValueError("Invalid translation response")
        translations.update(actual)
    with httpx.Client(timeout=120, headers={"X-Dubora-Client": client or "stremio-local"}) as http:
        for block in blocks:
            if not block.text.strip():
                continue
            if len(block.text) > 5000:
                raise ValueError("Subtitle exceeds gateway limit")
            if len(batch) >= 30 or chars + len(block.text) > 20000:
                send(batch, http)
                batch, chars = [], 0
            batch.append({"id": block.index, "text": block.text})
            chars += len(block.text)
        if batch:
            send(batch, http)
    output = replace_text(blocks, translations)
    assert_integrity(blocks, output)
    return build_srt(output)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("media_type", choices=["movie", "series"])
    parser.add_argument("media_id")
    parser.add_argument("source", type=Path)
    parser.add_argument("--gateway", default=os.getenv("DUBORA_GATEWAY_URL", "http://127.0.0.1:8000"))
    args = parser.parse_args()
    output = translate_srt(args.source.read_text(encoding="utf-8-sig"), args.gateway)
    ROOT.mkdir(parents=True, exist_ok=True)
    target = ROOT / (key(args.media_type, args.media_id) + ".srt")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=ROOT, delete=False) as handle:
        handle.write(output)
        temporary = Path(handle.name)
    try:
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    print(target)

if __name__ == "__main__":
    main()
