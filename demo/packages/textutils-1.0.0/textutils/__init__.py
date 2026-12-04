"""Synthetic Package A - Version 1.0.0 (Working)."""

__version__ = "1.0.0"


def clean_text(text: str) -> str:
    """Remove extra spaces and convert text to lowercase."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    return " ".join(text.strip().lower().split())