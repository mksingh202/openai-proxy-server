# proxy/audit.py
import os
import time
import fcntl
import orjson
import hashlib
from .utils import canonical_json, sha256_hex
from .crypto import Ed25519Signer

class AuditLogger:
    def __init__(self, path: str, key_path: str, signer_id: str):
        self.path = path
        self.signer_id = signer_id
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        os.makedirs(os.path.dirname(key_path), exist_ok=True)
        self.signer = Ed25519Signer(key_path)

    def _read_last_hash(self) -> str:
        if not os.path.exists(self.path):
            return "0"*64
        last = None
        with open(self.path, "rb") as f:
            for line in f:
                if line.strip():
                    last = line
        if not last:
            return "0"*64
        # prev_hash is sha256 of canonical JSON of previous line (decoded JSON)
        prev_obj = orjson.loads(last)
        # compute canonical JSON of prev_obj
        prev_canonical = canonical_json(prev_obj).encode()
        return sha256_hex(prev_canonical)

    def write_entry(self, request_id: str, input_hash: str, output_hash: str):
        ts = int(time.time()*1000)
        prev_hash = self._read_last_hash()
        entry = {
            "ts": ts,
            "request_id": request_id,
            "input_hash": input_hash,
            "output_hash": output_hash,
            "prev_hash": prev_hash,
        }
        # compute hash of canonical JSON for this line before signing
        canonical = canonical_json(entry).encode()
        entry_hash = sha256_hex(canonical)
        entry["hash"] = entry_hash
        entry["signer_id"] = self.signer_id
        entry["sig"] = self.signer.sign_hex(canonical)

        tmp_path = self.path + ".tmp"
        with open(tmp_path, "ab") as f:
            # advisory lock for atomic append
            fcntl.flock(f, fcntl.LOCK_EX)
            f.write(orjson.dumps(entry) + b"\n")
            f.flush()
            os.fsync(f.fileno())
            fcntl.flock(f, fcntl.LOCK_UN)
        os.replace(tmp_path, self.path)
