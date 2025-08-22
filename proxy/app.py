# proxy/app.py
import os
import time
import json
import asyncio
import httpx
import hashlib
from typing import Optional, AsyncGenerator
from fastapi import FastAPI, Request, Response, Header
from fastapi.responses import StreamingResponse, JSONResponse
from .audit import AuditLogger
from .utils import canonical_json, sha256_hex

OPENAI_API_BASE = os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
AUDIT_LOG_PATH = os.environ.get("AUDIT_LOG_PATH", "/data/audit/audit.jsonl")
SIGNER_ID = os.environ.get("SIGNER_ID", "dev-signer-001")
DEV_KEY_PATH = os.environ.get("DEV_ED25519_KEY_PATH", "/data/keys/dev_ed25519.key")

app = FastAPI(title="OpenAI-compatible Proxy with Auditing")

audit = AuditLogger(AUDIT_LOG_PATH, DEV_KEY_PATH, SIGNER_ID)

def upstream_headers(extra: dict = None):
    h = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }
    if extra:
        h.update(extra)
    return h

@app.post("/proxy/openai/v1/chat/completions")
async def proxy_chat_completions(request: Request):
    """
    Accepts JSON body compatible with OpenAI's /chat/completions.
    Supports both streaming and non-streaming. Streams are passed through unchanged
    except for additional 'rem.chunk' and a final 'rem.manifest' SSE event.
    """
    body = await request.json()
    stream = bool(body.get("stream", False))

    # Hash input for audit
    input_hash = sha256_hex(canonical_json(body).encode())

    # Forward upstream
    async with httpx.AsyncClient(base_url=OPENAI_API_BASE, timeout=None) as client:
        r = await client.post(
            "/chat/completions",
            headers=upstream_headers(),
            json=body
        )

        request_id = r.headers.get("x-request-id") or f"req_{int(time.time()*1000)}"

        if not stream:
            if r.status_code >= 400:
                # Still audit the failure
                payload = {"status": r.status_code, "body": r.text}
                output_hash = sha256_hex(payload["body"].encode())
                audit.write_entry(
                    request_id=request_id,
                    input_hash=input_hash,
                    output_hash=output_hash,
                )
                return Response(content=r.content, status_code=r.status_code, media_type=r.headers.get("content-type","application/json"))
            # Non-streaming: audit response body
            output_hash = sha256_hex(r.content)
            audit.write_entry(
                request_id=request_id,
                input_hash=input_hash,
                output_hash=output_hash,
            )
            return Response(content=r.content, status_code=r.status_code, media_type=r.headers.get("content-type","application/json"))

        # Streaming case
        if r.status_code >= 400:
            payload = {"status": r.status_code, "body": r.text}
            output_hash = sha256_hex(payload["body"].encode())
            audit.write_entry(
                request_id=request_id,
                input_hash=input_hash,
                output_hash=output_hash,
            )
            return Response(content=r.content, status_code=r.status_code, media_type=r.headers.get("content-type","application/json"))

        # We'll stream back to the client while computing frame hashes.
        # We also inject our own SSE events: `event: rem.chunk` with sha256 of each frame,
        # and a final `event: rem.manifest` before the upstream ends.
        async def sse_generator() -> AsyncGenerator[bytes, None]:
            final_hasher = hashlib.sha256()
            async for chunk in r.aiter_bytes():
                # Forward upstream chunk immediately
                yield chunk
                # Try to parse SSE frames (robust: split by double newline)
                try:
                    parts = chunk.split(b"\n\n")
                    for part in parts:
                        if not part.strip():
                            continue
                        # Hash the raw part
                        h = hashlib.sha256(part).hexdigest()
                        final_hasher.update(part)
                        # emit our rem.chunk event
                        meta = {"sha256": h, "ts": int(time.time()*1000)}
                        ev = f"event: rem.chunk\ndata: {json.dumps(meta)}\n\n".encode()
                        yield ev
                except Exception:
                    # On any parsing issue, still update final_hasher and continue
                    final_hasher.update(chunk)

            # inject final manifest
            manifest = {"final_sha256": final_hasher.hexdigest(), "signer_id": SIGNER_ID, "ts": int(time.time()*1000)}
            ev = f"event: rem.manifest\ndata: {json.dumps(manifest)}\n\n".encode()
            yield ev

            # Audit based on final stream hash
            output_hash = final_hasher.hexdigest()
            audit.write_entry(
                request_id=request_id,
                input_hash=input_hash,
                output_hash=output_hash,
            )

        return StreamingResponse(sse_generator(), media_type="text/event-stream")


@app.get("/healthz")
async def healthz():
    return {"ok": True, "ts": int(time.time()*1000)}
