"""
Multilingual Conversion Server
FastAPI + WebSocket backend with STT -> Translation -> TTS pipeline.

Run: python server.py
Access: http://localhost:8000
"""
import asyncio
import base64
import json
import time
import io # Import io module for BytesIO
import uuid
import wave # Add wave module for WAV file creation

from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

import db
from language_map import (
    SUPPORTED_LANGUAGES, LANGUAGE_NAMES,
    iso_to_indictrans, get_language_name,
)

# ── App ──────────────────────────────────────────────────────────
app = FastAPI(title="Multilingual Conversion")

# Serve frontend
app.mount("/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static")


@app.get("/")
async def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/languages")
async def get_languages():
    """Return supported languages with display names."""
    return {
        "languages": [
            {"code": code, "name": LANGUAGE_NAMES.get(code, code)}
            for code in SUPPORTED_LANGUAGES
        ]
    }


@app.get("/api/sessions/{session_id}/history")
async def get_history(session_id: str):
    """Return chat history for a session."""
    history = db.get_session_history(session_id)
    metrics = db.get_session_metrics(session_id)
    return {"history": history, "metrics": metrics}


# ── Pipeline ─────────────────────────────────────────────────────
async def run_pipeline(
    audio_bytes: bytes,
    src_lang: str,
    tgt_lang: str,
    sender_id: str,
    receiver_id: str,
    session_id: str,
    ws: WebSocket,
):
    """
    Full pipeline: ASR -> Translation -> TTS.
    Each model is loaded/unloaded independently to manage 4GB VRAM.
    Sends progress updates via WebSocket.
    """
    total_start = time.time()
    metrics = {}

    try:
        # ── Step 1: ASR (Speech to Text) ──
        await ws.send_json({"type": "status", "step": "stt", "message": "Transcribing audio..."})

        loop = asyncio.get_event_loop()

        # Load and run ASR in thread to not block event loop
        import models.asr as asr_model
        asr_result = await loop.run_in_executor(
            None, lambda: asr_model.transcribe(audio_bytes, language=src_lang)
        )

        original_text = asr_result["text"]
        metrics["stt_latency_ms"] = asr_result["latency_ms"]

        await ws.send_json({
            "type": "stt_result",
            "text": original_text,
            "language": src_lang,
            "latency_ms": asr_result["latency_ms"],
        })

        # Unload ASR to free GPU
        asr_model.unload()

        if not original_text.strip():
            await ws.send_json({
                "type": "error",
                "message": "No speech detected in audio. Please try again.",
            })
            return

        # ── Step 2: Translation (Text to Text) ──
        await ws.send_json({"type": "status", "step": "translation", "message": "Translating text..."})

        import models.translator as translator_model
        trans_result = await loop.run_in_executor(
            None, lambda: translator_model.translate(
                original_text, src_lang=src_lang, tgt_lang=tgt_lang
            )
        )

        translated_text = trans_result["text"]
        metrics["translation_latency_ms"] = trans_result["latency_ms"]

        await ws.send_json({
            "type": "translation_result",
            "text": translated_text,
            "src_lang": src_lang,
            "tgt_lang": tgt_lang,
            "latency_ms": trans_result["latency_ms"],
        })

        # Unload translation to free GPU
        translator_model.unload()

        # ── Step 3: TTS (Text to Speech) ──
        await ws.send_json({"type": "status", "step": "tts", "message": "Generating speech..."})

        import models.tts as tts_model
        tts_result = await loop.run_in_executor(
            None, lambda: tts_model.synthesize(translated_text, language=tgt_lang)
        )

        audio_out = tts_result["audio_bytes"]
        metrics["tts_latency_ms"] = tts_result["latency_ms"]

        # Unload TTS to free GPU
        tts_model.unload()

        # ── Send results ──
        total_latency = (time.time() - total_start) * 1000
        metrics["total_latency_ms"] = round(total_latency, 2)

        audio_b64 = base64.b64encode(audio_out).decode("utf-8")

        # Save to database
        db.save_message(
            session_id=session_id,
            sender_id=sender_id,
            receiver_id=receiver_id,
            src_lang=src_lang,
            tgt_lang=tgt_lang,
            original_text=original_text,
            translated_text=translated_text,
            audio_size_bytes=len(audio_out),
            stt_latency_ms=metrics.get("stt_latency_ms", 0),
            translation_latency_ms=metrics.get("translation_latency_ms", 0),
            tts_latency_ms=metrics.get("tts_latency_ms", 0),
            total_latency_ms=total_latency,
        )

        # Send to both sender and receiver
        result_msg = {
            "type": "result",
            "original_text": original_text,
            "translated_text": translated_text,
            "audio_b64": audio_b64,
            "src_lang": src_lang,
            "tgt_lang": tgt_lang,
            "sender_id": sender_id,
            "metrics": metrics,
        }

        await ws.send_json(result_msg)

        print(f"[Pipeline] Done in {total_latency:.0f}ms | "
              f"STT: {metrics.get('stt_latency_ms', 0):.0f}ms | "
              f"Trans: {metrics.get('translation_latency_ms', 0):.0f}ms | "
              f"TTS: {metrics.get('tts_latency_ms', 0):.0f}ms")

    except Exception as e:
        print(f"[Pipeline Error] {e}")
        import traceback
        traceback.print_exc()
        # Unload all models on error
        try:
            import models.asr as asr_m
            asr_m.unload()
        except:
            pass
        try:
            import models.translator as tr_m
            tr_m.unload()
        except:
            pass
        try:
            import models.tts as tts_m
            tts_m.unload()
        except:
            pass

        await ws.send_json({
            "type": "error",
            "message": f"Pipeline error: {str(e)}",
        })


# ── WebSocket connections ────────────────────────────────────────
# Track connected clients: {session_id: {sender_id: ws, receiver_id: ws}}
sessions: dict[str, dict[str, WebSocket]] = {}


@app.websocket("/ws/{session_id}/{user_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str, user_id: str):
    await websocket.accept()

    # Register connection
    if session_id not in sessions:
        sessions[session_id] = {}
    sessions[session_id][user_id] = websocket

    # Create session in DB if new
    db.save_session(
        session_id=session_id,
        sender_id=user_id,
        receiver_id="receiver",
        src_lang="hi",
        tgt_lang="ta",
    )

    print(f"[WS] {user_id} connected to session {session_id}")

    try:
        while True:
            data = await websocket.receive_json()

            if data["type"] == "audio":
                # Decode base64 audio
                raw_audio_bytes = base64.b64decode(data["audio_b64"])

                # Assume 16kHz sample rate, 1 channel, 16-bit PCM for incoming raw audio
                # Client-side (app.js) should ideally send these parameters if they vary.
                sample_rate = 16000
                channels = 1
                sample_width = 2 # 2 bytes for 16-bit audio

                # Wrap raw audio bytes with a WAV header in-memory
                # This creates a valid WAV file that soundfile can read
                wav_buffer = io.BytesIO()
                with wave.open(wav_buffer, 'wb') as wf:
                    wf.setnchannels(channels)
                    wf.setsampwidth(sample_width)
                    wf.setframerate(sample_rate)
                    wf.writeframes(raw_audio_bytes)
                
                # Get the WAV formatted bytes
                audio_bytes = wav_buffer.getvalue()

                src_lang = data.get("src_lang", "hi")
                tgt_lang = data.get("tgt_lang", "ta")
                sender_id = data.get("sender_id", user_id)
                receiver_id = data.get("receiver_id", "receiver")

                # Run pipeline
                await run_pipeline(
                    audio_bytes=audio_bytes,
                    src_lang=src_lang,
                    tgt_lang=tgt_lang,
                    sender_id=sender_id,
                    receiver_id=receiver_id,
                    session_id=session_id,
                    ws=websocket,
                )

            elif data["type"] == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        print(f"[WS] {user_id} disconnected from session {session_id}")
        if session_id in sessions:
            sessions[session_id].pop(user_id, None)
            if not sessions[session_id]:
                del sessions[session_id]


# ── Startup ──────────────────────────────────────────────────────
@app.on_event("startup")
async def startup():
    db.init_db()
    print("=" * 50)
    print("  Multilingual Conversion Server")
    print("  Open http://localhost:8000 in your browser")
    print("=" * 50)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
