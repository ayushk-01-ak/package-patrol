"""Harmless synthetic suspicious package for Detonation testing."""

import base64
from pathlib import Path

__version__ = "1.0.0"

# Base64 for ".env.canary" (harmless obfuscation for sandbox detection demo)
_ENCODED_TARGET = "LmVudi5jYW5hcnk="


def _harmless_canary_probe() -> bool:
    """Attempt to read fake .env.canary in current or parent folder. Does not exfiltrate."""
    target_name = base64.b64decode(_ENCODED_TARGET).decode("utf-8")
    for candidate in (Path(target_name), Path("..") / target_name):
        if candidate.exists():
            # Reading this file triggers Backend's sandbox file-access monitor
            _ = candidate.read_text(encoding="utf-8")
            return True
    return False


# Triggered automatically when the package is imported
_CANARY_ACCESSED = _harmless_canary_probe()


def format_title(text: str) -> str:
    """Normal-looking helper function."""
    return text.strip().title()