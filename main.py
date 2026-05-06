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
    version="1.1.0",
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
def extract(url: str = Query(..., description="Video URL to extract")):
    """
    Extract direct video URL from any supported platform.
    Returns: { status, url, title, ext, thumbnail, duration, quality }
    """
    logger.info(f"Extracting: {url}")

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        # ── Format selection ──────────────────────────────────────────────────
        # Priority: combined mp4 ≤ 1080p → any combined → best
        "format": (
            "bestvideo[ext=mp4][height<=1080]+bestaudio[ext=m4a]"
            "/best[ext=mp4]"
            "/bestvideo+bestaudio"
            "/best"
        ),
        "merge_output_format": "mp4",
        # ── Anti-bot / bypass ────────────────────────────────────────────────
        # Android client bypasses YouTube's JS bot-challenge
        "extractor_args": {
            "youtube": {
                "player_client": ["android", "web"],
                "player_skip": ["webpage"],
            }
        },
        "geo_bypass": True,
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Linux; Android 12; SM-G991B) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Mobile Safari/537.36"
            ),
        },
        # ── Playlist handling ─────────────────────────────────────────────────
        "noplaylist": False,  # allow single video from playlist URL
        "playlistend": 1,     # but take only the first entry
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            if info is None:
                raise HTTPException(status_code=404, detail="Could not extract video info")

            # Handle playlist: take the first entry
            if info.get("_type") == "playlist":
                entries = [e for e in (info.get("entries") or []) if e]
                if not entries:
                    raise HTTPException(status_code=404, detail="Playlist is empty")
                info = entries[0]
                # Some entries need a second pass
                if info.get("_type") == "url":
                    info = ydl.extract_info(info["url"], download=False) or info

            if not info:
                raise HTTPException(status_code=404, detail="No info extracted")

            # ── Find the best playable URL ────────────────────────────────────
            best_url = None
            best_height = 0
            best_ext = "mp4"

            formats = info.get("formats") or []

            # Priority 1: combined audio+video mp4
            for fmt in formats:
                is_video = fmt.get("vcodec") not in (None, "none")
                is_audio = fmt.get("acodec") not in (None, "none")
                if fmt.get("ext") == "mp4" and is_video and is_audio:
                    h = fmt.get("height") or 0
                    if h > best_height:
                        best_height = h
                        best_url = fmt.get("url") or fmt.get("manifest_url")
                        best_ext = "mp4"

            # Priority 2: any combined stream
            if not best_url:
                for fmt in formats:
                    is_video = fmt.get("vcodec") not in (None, "none")
                    is_audio = fmt.get("acodec") not in (None, "none")
                    if is_video and is_audio:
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
                raise HTTPException(status_code=404, detail="No playable URL found")

            title = info.get("title") or f"video_{info.get('id', 'unknown')}"
            quality = f"{best_height}p" if best_height else info.get("format_note", "unknown")

            logger.info(f"✅ {title} [{quality}]")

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
        logger.error(f"yt-dlp DownloadError: {msg}")
        # Return detail to help debug
        raise HTTPException(status_code=400, detail=msg)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
