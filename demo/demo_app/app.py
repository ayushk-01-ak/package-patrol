"""Small demo application that depends on textutils."""

from textutils import clean_text


def prepare_ticket(title: str, tag: str) -> dict:
    """Clean a support ticket's title and tag into a standard dictionary."""
    return {
        "title": clean_text(title),
        "tag": clean_text(tag),
        "slug": f"{clean_text(tag)}-{clean_text(title).replace(' ', '_')}",
    }