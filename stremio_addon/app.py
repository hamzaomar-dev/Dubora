"""Local prototype: serves pre-translated SRT files; no stream access."""
import hashlib
import os
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])
ROOT = Path(os.getenv("DUBORA_SUBTITLE_DIR", "stremio_subtitles"))
BASE = os.getenv("DUBORA_ADDON_URL", "http://127.0.0.1:7000").rstrip("/")

@app.get("/manifest.json")
def manifest():
    return {"id":"com.dubora.subtitles","version":"0.1.0","name":"Dubora Arabic (prototype)",
            "description":"Arabic subtitles from Dubora","resources":["subtitles"],
            "types":["movie","series"],"catalogs":[],"idPrefixes":["tt"]}

def key(media_type, media_id):
    return hashlib.sha256(f"{media_type}:{media_id}".encode()).hexdigest()

@app.get("/subtitles/{media_type}/{media_id}.json")
@app.get("/subtitles/{media_type}/{media_id}/{extra}.json")
def subtitles(media_type: str, media_id: str, extra: str = ""):
    if media_type not in ("movie", "series"):
        return {"subtitles":[]}
    name = key(media_type, media_id)
    if not (ROOT / f"{name}.srt").is_file():
        return {"subtitles":[]}
    return {"subtitles":[{"id":name,"lang":"ara","url":f"{BASE}/files/{name}.srt"}]}

@app.get("/files/{name}.srt")
def subtitle_file(name: str):
    if len(name) != 64 or any(c not in "0123456789abcdef" for c in name):
        raise HTTPException(404)
    path = ROOT / f"{name}.srt"
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="application/x-subrip")
