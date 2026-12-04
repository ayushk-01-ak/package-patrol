"""Synthetic Package A - Version 2.0.0 (Breaking Change: clean_text renamed)."""

__version__ = "2.0.0"


def normalize_text(text: str) -> str:
    """Renamed version of clean_text() in v2.0.0."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return " ".join(text.strip().lower().split())