import re

PREFIX_MAP = {
    "PAYPAL": "PAYPAL",
    "PAYPAL *": "PAYPAL",
    "GOOGLE": "GOOGLE",
    "AMZN": "AMAZON",
    "AMAZON": "AMAZON",
}

PHONE_RE = re.compile(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b")
CARD_RE = re.compile(r"\*{2,}\d+|\*+\s*\d+")
STATE_ZIP_RE = re.compile(r"\b[A-Z]{2}\s*\d{5}(?:-\d{4})?\b")
DIGIT_RE = re.compile(r"\b\d+\b")
NON_ALPHA_RE = re.compile(r"[^A-Z\s]")
MULTI_SPACE_RE = re.compile(r"\s+")


def normalize_vendor(description: str) -> str:
    text = (description or "").upper()
    text = PHONE_RE.sub("", text)
    text = CARD_RE.sub("", text)
    text = STATE_ZIP_RE.sub("", text)
    text = text.strip()

    for prefix, label in PREFIX_MAP.items():
        if text.startswith(prefix):
            text = label
            break

    text = DIGIT_RE.sub("", text)
    text = NON_ALPHA_RE.sub("", text)
    text = MULTI_SPACE_RE.sub(" ", text)
    return text.strip()
