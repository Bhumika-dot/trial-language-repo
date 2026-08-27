"""
ASR (Automatic Speech Recognition) wrapper using IndicConformer 600M.
Lazy loading: model only loads into GPU when needed, frees memory after use.
"""
import gc
import io
import time
import numpy as np
import soundfile as sf
import torch
from language_map import iso_to_indictrans

MODEL_NAME = "ai4bharat/indic-conformer-600m-multilingual"
TARGET_SAMPLE_RATE = 16000

_model = None
_model_device = None


def _load_model():
    """Lazy load the ASR model into GPU."""
    global _model, _model_device
    if _model is None:
        from transformers import AutoModel
        print("[ASR] Loading IndicConformer 600M...")
        _model = AutoModel.from_pretrained(
            MODEL_NAME, trust_remote_code=True
        )
        _model_device = "cuda" if torch.cuda.is_available() else "cpu"
        _model.to(_model_device)
        print(f"[ASR] Model loaded on {_model_device}")
    return _model


def unload():
    """Unload model to free GPU memory."""
    global _model, _model_device
    if _model is not None:
        del _model
        _model = None
        _model_device = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        print("[ASR] Model unloaded")


def transcribe(audio_bytes: bytes, language: str = "hi", decoder: str = "ctc") -> dict:
    """
    Transcribe audio bytes to text.

    Args:
        audio_bytes: Raw audio data (WAV format)
        language: ISO 639-1 language code
        decoder: "ctc" (faster) or "rnnt" (more accurate)

    Returns:
        dict with keys: text, language, latency_ms
    """
    start = time.time()

    model = _load_model()

    # Read audio
    audio_data, sr = sf.read(io.BytesIO(audio_bytes))

    # Convert to mono if stereo
    if len(audio_data.shape) > 1:
        audio_data = np.mean(audio_data, axis=1)

    # Convert to tensor
    wav = torch.from_numpy(audio_data).float().unsqueeze(0)

    # Resample if needed
    if sr != TARGET_SAMPLE_RATE:
        import torchaudio
        resampler = torchaudio.transforms.Resample(
            orig_freq=sr, new_freq=TARGET_SAMPLE_RATE
        )
        wav = resampler(wav)

    wav = wav.to(_model_device)

    # Transcribe
    with torch.no_grad():
        transcription = model(wav, language, decoder)

    text = transcription.strip() if isinstance(transcription, str) else str(transcription)
    latency = (time.time() - start) * 1000

    return {
        "text": text,
        "language": language,
        "latency_ms": round(latency, 2),
    }
