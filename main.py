"""
DLM Video Extractor API
FastAPI + yt-dlp backend — extract direct video URLs from any supported platform.
Supports: Facebook, YouTube, Instagram, TikTok, Twitter/X, Vimeo, Reddit, etc.
"""

import os
import logging
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import yt_dlp

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="DLM Video Extractor API",
    description="Extract direct video URLs using yt-dlp",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Health check ──────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"status": "ok", "message": "DLM Video Extractor API is running"}

@app.get("/ping")
def ping():
    return {"pong": True}


# ── Main extraction endpoint ──────────────────────────────────────────────────

@app.get("/extract")
def extract(url: str = Query(..., description="Video URL to extract (Facebook, YouTube, Instagram, TikTok...)")):
    """
    Extract direct video URL from any supported platform.
    Returns: { status, url, title, ext, thumbnail, duration, quality }
    """
    logger.info(f"Extracting: {url}")

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        # Prefer combined audio+video MP4, fallback to best available
        "format": "bestvideo[ext=mp4][height<=1080]+bestaudio[ext=m4a]/best[ext=mp4]/bestvideo+bestaudio/best",
        # Merge into single file when needed (requires ffmpeg)
        "merge_output_format": "mp4",
        # Don't fail on geo-restricted content
        "geo_bypass": True,
        # Follow redirects
        "noplaylist": False,  # Allow single video from playlist URL
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            if info is None:
                raise HTTPException(status_code=404, detail="Could not extract video info")

            # Handle playlist: take the first entry
            if info.get("_type") == "playlist":
                entries = list(info.get("entries") or [])
                if not entries:
                    raise HTTPException(status_code=404, detail="Playlist is empty")
                info = entries[0]
                # Some entries need a second extraction pass
                if info and info.get("_type") == "url":
                    info = ydl.extract_info(info["url"], download=False)

            if not info:
                raise HTTPException(status_code=404, detail="No info extracted")

            # ── Find the best playable URL ────────────────────────────────────
            best_url = None
            best_height = 0
            best_ext = "mp4"

            formats = info.get("formats") or []

            # Priority 1: combined audio+video mp4
            for fmt in formats:
                if (fmt.get("ext") == "mp4"
                        and fmt.get("vcodec") not in (None, "none")
                        and fmt.get("acodec") not in (None, "none")):
                    h = fmt.get("height") or 0
                    if h > best_height:
                        best_height = h
                        best_url = fmt.get("url") or fmt.get("manifest_url")
                        best_ext = fmt.get("ext", "mp4")

            # Priority 2: any combined stream
            if not best_url:
                for fmt in formats:
                    if (fmt.get("vcodec") not in (None, "none")
                            and fmt.get("acodec") not in (None, "none")):
                        h = fmt.get("height") or 0
                        if h > best_height:
                            best_height = h
                            best_url = fmt.get("url") or fmt.get("manifest_url")
                            best_ext = fmt.get("ext", "mp4")

            # Priority 3: fallback to top-level url
            if not best_url:
                best_url = info.get("url") or info.get("manifest_url")
                best_ext = info.get("ext", "mp4")

            if not best_url:
                raise HTTPException(status_code=404, detail="No playable URL found in formats")

            title = info.get("title") or f"video_{info.get('id', 'unknown')}"
            quality = f"{best_height}p" if best_height else info.get("format_note", "unknown")

            logger.info(f"✅ Extracted: {title} [{quality}]")

            return {
                "status": "ok",
                "url": best_url,
                "title": title,
                "ext": best_ext,
                "thumbnail": info.get("thumbnail"),
                "duration": info.get("duration"),
                "quality": quality,
                "uploader": info.get("uploader"),
            }

    except HTTPException:
        raise
    except yt_dlp.utils.DownloadError as e:
        msg = str(e)
        logger.error(f"yt-dlp error: {msg}")
        raise HTTPException(status_code=400, detail=msg)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
