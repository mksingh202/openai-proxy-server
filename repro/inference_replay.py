# repro/inference_replay.py
"""
Reads a single JSONL audit entry and replays to OpenAI for deterministic comparison.
Usage:
  OPENAI_API_KEY=sk-... python repro/inference_replay.py --jsonl data/audit/audit.jsonl --line 1
"""
import os
import json
import argparse
import httpx
import hashlib
from pathlib import Path

OPENAI_API_BASE = os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

def sha256_hex(b: bytes) -> str:
    import hashlib
    return hashlib.sha256(b).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", required=True, help="Path to audit JSONL")
    ap.add_argument("--line", type=int, required=True, help="1-based line number to replay")
    ap.add_argument("--stream", action="store_true", help="Force streaming on replay")
    args = ap.parse_args()

    lines = Path(args.jsonl).read_text().splitlines()
    entry = json.loads(lines[args.line-1])

    # For this demo, we can't reconstruct the exact original payload from hashes alone.
    # In a real system, you'd store a redacted_input blob. We'll demo with a fixed prompt.
    payload = {
        "model": "gpt-4o-mini",
        "messages": [{"role":"user","content":"Say the word 'hello' exactly once."}],
        "temperature": 0,
    }
    if args.stream or os.environ.get("FORCE_STREAM") == "1":
        payload["stream"] = True

    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }

    with httpx.Client(base_url=OPENAI_API_BASE, timeout=None) as client:
        r = client.post("/chat/completions", headers=headers, json=payload, stream=payload.get("stream", False))
        if payload.get("stream"):
            final_hasher = hashlib.sha256()
            for chunk in r.iter_bytes():
                final_hasher.update(chunk)
            print("stream_output_hash=", final_hasher.hexdigest())
        else:
            out = r.content
            print("output_hash=", sha256_hex(out))

if __name__ == "__main__":
    main()
