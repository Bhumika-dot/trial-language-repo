"""
TTS (Text-to-Speech) wrapper using Indic Parler-TTS.
Lazy loading: model only loads into GPU when needed, frees memory after use.
"""
import gc
import io
import time
import numpy as np
import soundfile as sf
import torch
from language_map import get_tts_description

MODEL_NAME = "ai4bharat/indic-parler-tts"

_model = None
_tokenizer = None
_desc_tokenizer = None
_device = None


def _load_model():
    """Lazy load the TTS model into GPU."""
    global _model, _tokenizer, _desc_tokenizer, _device
    if _model is None:
        from parler_tts import ParlerTTSForConditionalGeneration
        from transformers import AutoTokenizer

        print("[TTS] Loading Indic Parler-TTS...")
        _device = "cuda" if torch.cuda.is_available() else "cpu"

        _model = ParlerTTSForConditionalGeneration.from_pretrained(
            MODEL_NAME
        ).to(_device)

        _tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
        _desc_tokenizer = AutoTokenizer.from_pretrained(
            _model.config.text_encoder._name_or_path
        )

        print(f"[TTS] Model loaded on {_device}")
    return _model, _tokenizer, _desc_tokenizer, _device


def unload():
    """Unload model to free GPU memory."""
    global _model, _tokenizer, _desc_tokenizer, _device
    if _model is not None:
        del _model
        del _tokenizer
        del _desc_tokenizer
        _model = None
        _tokenizer = None
        _desc_tokenizer = None
        _device = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        print("[TTS] Model unloaded")


def synthesize(text: str, language: str = "hi") -> dict:
    """
    Convert text to speech audio.

    Args:
        text: Text to speak
        language: ISO 639-1 language code

    Returns:
        dict with keys: audio_bytes (WAV), sample_rate, language, latency_ms
    """
    start = time.time()

    model, tokenizer, desc_tokenizer, device = _load_model()

    description = get_tts_description(language)

    description_input = desc_tokenizer(
        description, return_tensors="pt"
    ).to(device)

    prompt_input = tokenizer(
        text, return_tensors="pt"
    ).to(device)

    # Generate audio
    with torch.no_grad():
        generation = model.generate(
            input_ids=description_input.input_ids,
            attention_mask=description_input.attention_mask,
            prompt_input_ids=prompt_input.input_ids,
            prompt_attention_mask=prompt_input.attention_mask,
        )

    audio = generation.cpu().numpy().squeeze()
    sample_rate = model.config.sampling_rate

    # Write to WAV bytes
    buf = io.BytesIO()
    sf.write(buf, audio, sample_rate, format="WAV")
    buf.seek(0)
    audio_bytes = buf.read()

    latency = (time.time() - start) * 1000

    return {
        "audio_bytes": audio_bytes,
        "sample_rate": sample_rate,
        "language": language,
        "latency_ms": round(latency, 2),
    }

