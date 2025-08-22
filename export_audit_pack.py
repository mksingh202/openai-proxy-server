# export_audit_pack.py
"""
Builds audit_pack.zip with:
- MANIFEST.json + signature placeholder
- audit/*.jsonl
- repro/inference_replay.py
- docs/README.md
"""
import os, json, zipfile, hashlib, time, pathlib

BASE = pathlib.Path(".")
DATA = BASE / "data"
AUDIT = DATA / "audit"
DOCS = BASE / "docs"
REPRO = BASE / "repro"
PACK = BASE / "audit_pack.zip"

DOCS.mkdir(exist_ok=True, parents=True)
AUDIT.mkdir(exist_ok=True, parents=True)

manifest = {
    "created_ts": int(time.time()*1000),
    "signer_id": os.environ.get("SIGNER_ID","dev-signer-001"),
    "files": []
}

def add_file(z: zipfile.ZipFile, p: pathlib.Path, arc: str):
    z.write(p, arcname=arc)
    with open(p, "rb") as f:
        manifest["files"].append({
            "path": arc,
            "sha256": hashlib.sha256(f.read()).hexdigest()
        })

with zipfile.ZipFile(PACK, "w", compression=zipfile.ZIP_DEFLATED) as z:
    # docs
    readme = DOCS / "README.md"
    readme.write_text("# Audit Pack\n\nSee top-level README.md for usage.\n")
    add_file(z, readme, "docs/README.md")
    # audit logs
    for p in AUDIT.glob("*.jsonl"):
        add_file(z, p, f"audit/{p.name}")
    # repro
    add_file(z, REPRO / "inference_replay.py", "repro/inference_replay.py")
    # manifest
    man_path = BASE / "MANIFEST.json"
    man_path.write_text(json.dumps(manifest, indent=2))
    add_file(z, man_path, "MANIFEST.json")
    # placeholder signature
    sig_path = BASE / "MANIFEST.sig"
    sig_path.write_text("placeholder-signature")
    add_file(z, sig_path, "MANIFEST.sig")

print(f"wrote {PACK}")
