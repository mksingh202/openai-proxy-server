# OpenAI-Compatible Proxy with Signed JSONL Audit Chain

This repo provides:
- A proxy at `/proxy/openai/v1/chat/completions` that forwards to OpenAI, supports non-streaming and streaming.
- SSE passthrough with **per-frame sha256** reported as `rem.chunk` events, plus a final `rem.manifest` event.
- Append-only JSONL **audit log** with chained `prev_hash`, `hash` and **Ed25519 signature** per line.
- A **replay** script to reproduce outputs.
- An **audit pack exporter** that zips logs, manifest, replay script, and minimal docs.

## Quick Start (Docker)

```bash
# 1) Create data dirs and dev key will be generated automatically on first run
mkdir -p data/audit data/keys

# 2) Run the proxy
OPENAI_API_KEY=sk-... docker-compose up --build
```

Health check:
```bash
curl -s http://localhost:8080/healthz
```

## Example Requests

### Non-streaming
```bash
curl -s http://localhost:8080/proxy/openai/v1/chat/completions   -H "Content-Type: application/json"   -d '{
    "model": "gpt-4o-mini",
    "messages": [{"role":"user","content":"Hello Proxy Non-Streaming"}],
    "temperature": 0
  }'
```

### Streaming (SSE)
```bash
curl -N http://localhost:8080/proxy/openai/v1/chat/completions   -H "Content-Type: application/json"   -d '{
    "model": "gpt-4o-mini",
    "messages": [{"role":"user","content":"Hello Proxy Streaming"}],
    "temperature": 0,
    "stream": true
  }'
```

You will see upstream SSE frames plus our injected events:
```
event: rem.chunk
data: {"sha256":"...","ts":...}

event: rem.manifest
data: {"final_sha256":"...","signer_id":"dev-signer-001","ts":...}
```

## Audit Log Format

Append-only JSONL at `data/audit/audit.jsonl` with fields:
```
ts, request_id, input_hash, output_hash, prev_hash, hash, sig, signer_id
```
Each line:
- `prev_hash` = sha256 of **canonical JSON** of previous entry
- `hash` = sha256 of canonical JSON of current entry (without `sig` and `signer_id`? In this demo we include them in the canonical)
- `sig` = Ed25519 signature of canonical JSON of current entry
- Atomic write via temp+rename and fsync

## Replay

```bash
OPENAI_API_KEY=sk-... python repro/inference_replay.py --jsonl data/audit/audit.jsonl --line 1
```

For streaming, add `--stream`.

## Export Audit Pack

```bash
python export_audit_pack.py
# produces audit_pack.zip containing:
# - MANIFEST.json + MANIFEST.sig
# - audit/*.jsonl
# - repro/inference_replay.py
# - docs/README.md
```

## Notes

- In production, store the signing key in KMS/HSM; here it's generated locally at `data/keys/dev_ed25519.key`.
- Deterministic reproduction depends on model support for `seed`; we use `temperature=0` as a fallback.
- This demo focuses on required plumbing; extend with request/response redaction and richer manifests as needed.
