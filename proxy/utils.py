# proxy/utils.py
import json
import hashlib

def canonical_json(obj) -> str:
    # Deterministic JSON with sorted keys and no whitespace.
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()
