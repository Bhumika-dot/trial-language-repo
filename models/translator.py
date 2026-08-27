"""
Translation wrapper using IndicTrans2 (Indic-Indic 320M).
Lazy loading: model only loads into GPU when needed, frees memory after use.

Uses native tokenizer preprocessing (no IndicTransToolkit dependency).
"""
import gc
import os
import re
import time
import torch
from language_map import iso_to_indictrans

MODEL_NAME = "ai4bharat/indictrans2-indic-indic-dist-320M"

_model = None
_tokenizer = None
_device = None


def _load_model():
    """Lazy load the translation model into GPU."""
    global _model, _tokenizer, _device
    if _model is None:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        hf_token = os.getenv("HF_TOKEN", "")

        print("[Translation] Loading IndicTrans2 320M...")
        _device = "cuda" if torch.cuda.is_available() else "cpu"

        _tokenizer = AutoTokenizer.from_pretrained(
            MODEL_NAME, trust_remote_code=True, token=hf_token
        )
        _model = AutoModelForSeq2SeqLM.from_pretrained(
            MODEL_NAME, trust_remote_code=True,
            dtype=torch.float32, token=hf_token
        ).to(_device)

        print(f"[Translation] Model loaded on {_device}")
    return _model, _tokenizer, _device


def unload():
    """Unload model to free GPU memory."""
    global _model, _tokenizer, _device
    if _model is not None:
        del _model
        del _tokenizer
        _model = None
        _tokenizer = None
        _device = None
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        print("[Translation] Model unloaded")


def _preprocess_text(text: str, src_lang: str, tgt_lang: str) -> str:
    """
    Simple preprocessing for IndicTrans2.
    IndicTrans2 expects the input as raw text with language tag prefix.
    The tokenizer with trust_remote_code handles the rest.
    """
    # Clean text
    text = text.strip()
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text)
    return text


def _postprocess_text(text: str) -> str:
    """Clean up model output."""
    text = text.strip()
    # Remove language tag artifacts
    text = re.sub(r'^(>>[a-z_]+<<\s*)', '', text)
    # Clean up tokenization artifacts
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def translate(text: str, src_lang: str = "hi", tgt_lang: str = "ta") -> dict:
    """
    Translate text between Indian languages.

    Args:
        text: Source text
        src_lang: ISO 639-1 source language code
        tgt_lang: ISO 639-1 target language code

    Returns:
        dict with keys: text, src_lang, tgt_lang, latency_ms
    """
    start = time.time()

    model, tokenizer, device = _load_model()

    # Convert ISO codes to IndicTrans2 format
    src_it = iso_to_indictrans(src_lang)
    tgt_it = iso_to_indictrans(tgt_lang)

    # Preprocess
    clean_text = _preprocess_text(text, src_it, tgt_it)

    # Tokenize with source language context
    inputs = tokenizer(
        clean_text,
        padding="longest",
        truncation=True,
        max_length=256,
        return_tensors="pt"
    ).to(device)

    # Translate
    with torch.no_grad():
        generated_tokens = model.generate(
            **inputs,
            use_cache=False,
            min_length=0,
            max_length=256,
            num_beams=4,
            num_return_sequences=1,
        )

    # Decode
    decoded = tokenizer.batch_decode(
        generated_tokens.detach().cpu().tolist(),
        skip_special_tokens=True,
        clean_up_tokenization_spaces=True,
    )

    # Postprocess
    result_text = _postprocess_text(decoded[0])

    latency = (time.time() - start) * 1000

    return {
        "text": result_text,
        "src_lang": src_lang,
        "tgt_lang": tgt_lang,
        "latency_ms": round(latency, 2),
    }
