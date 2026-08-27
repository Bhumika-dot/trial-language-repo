"""
Language code mapping between the three models.

ASR (IndicConformer) uses: "hi", "ta", "bn", etc. (ISO 639-1)
Translation (IndicTrans2) uses: "hin_Deva", "tam_Taml", "ben_Beng", etc. (BCP-47 + script)
TTS (Parler-TTS) uses: "hi", "ta", "bn", etc. (ISO 639-1)
"""

# ── ISO 639-1 → IndicTrans2 BCP-47 ──────────────────────────────
ISO_TO_INDICTRANS = {
    "as": "asm_Beng",
    "bn": "ben_Beng",
    "brx": "asm_Beng",
    "doi": "doi_Deva",
    "en": "eng_Latn",
    "gu": "guj_Gujr",
    "hi": "hin_Deva",
    "kn": "kan_Knda",
    "kok": "kon_Knda",
    "mai": "mai_Deva",
    "ml": "mal_Mlym",
    "mni": "mni_Mtei",
    "mr": "mar_Deva",
    "ne": "nep_Deva",
    "or": "ory_Orya",
    "pa": "pan_Guru",
    "sa": "san_Deva",
    "sat": "sat_Olck",
    "sd": "snd_Arab",
    "ta": "tam_Taml",
    "te": "tel_Telu",
    "ur": "urd_Arab",
}

# ── Reverse: IndicTrans2 BCP-47 → ISO 639-1 ────────────────────
INDICTRANS_TO_ISO = {v: k for k, v in ISO_TO_INDICTRANS.items()}

# ── Language display names ───────────────────────────────────────
LANGUAGE_NAMES = {
    "as": "Assamese",
    "bn": "Bengali",
    "brx": "Bodo",
    "doi": "Dogri",
    "en": "English",
    "gu": "Gujarati",
    "hi": "Hindi",
    "kn": "Kannada",
    "kok": "Konkani",
    "mai": "Maithili",
    "ml": "Malayalam",
    "mni": "Manipuri",
    "mr": "Marathi",
    "ne": "Nepali",
    "or": "Odia",
    "pa": "Punjabi",
    "sa": "Sanskrit",
    "sat": "Santali",
    "sd": "Sindhi",
    "ta": "Tamil",
    "te": "Telugu",
    "ur": "Urdu",
}

# ── Supported language codes (ISO 639-1) ────────────────────────
SUPPORTED_LANGUAGES = list(ISO_TO_INDICTRANS.keys())

# ── Parler-TTS speaker descriptions ─────────────────────────────
TTS_DESCRIPTIONS = {
    "hi": "Rohit speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "bn": "Arjun speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "gu": "Yash speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "kn": "Suresh speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "ml": "Harish speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "mr": "Sanjay speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "ta": "Jaya speaks in a clear, natural and moderately paced female voice. The recording is very high quality with no background noise.",
    "te": "Prakash speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "pa": "Divjot speaks in a clear, natural and moderately paced voice. The recording is very high quality with no background noise.",
    "as": "Amit speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "or": "Manas speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "sa": "Aryan speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "ne": "Amrita speaks in a clear, natural and moderately paced female voice. The recording is very high quality with no background noise.",
    "mni": "Laishram speaks in a clear, natural and moderately paced voice. The recording is very high quality with no background noise.",
    "brx": "Bikram speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "doi": "Karan speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "en": "Thomas speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "mai": "Arun speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "kok": "Rajan speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "sat": "Soma speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
    "sd": "Farhan speaks in a clear, natural and moderately paced male voice. The recording is very high quality with no background noise.",
}


def iso_to_indictrans(code: str) -> str:
    """Convert ISO 639-1 code to IndicTrans2 BCP-47 format."""
    return ISO_TO_INDICTRANS.get(code, "hin_Deva")


def indictrans_to_iso(code: str) -> str:
    """Convert IndicTrans2 BCP-47 format to ISO 639-1 code."""
    return INDICTRANS_TO_ISO.get(code, "hi")


def get_tts_description(code: str) -> str:
    """Get Parler-TTS speaker description for a language."""
    return TTS_DESCRIPTIONS.get(
        code,
        "A clear, natural and moderately paced speaker delivers the speech. The recording is very high quality with no background noise."
    )


def get_language_name(code: str) -> str:
    """Get human-readable language name from ISO 639-1 code."""
    return LANGUAGE_NAMES.get(code, code)
