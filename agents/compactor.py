"""Build-log context compactor and deterministic error-signature generator.

No LLM is used here: log cleaning and repeated-error detection must be
100% deterministic so the agent never misses a failure or loops silently.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

# Lines that add noise without helping diagnose a dependency failure
_NOISE_PREFIXES = (
    "collecting ",
    "downloading ",
    "using cached ",
    "requirement already satisfied:",
    "installing collected packages:",
    "building wheel for ",
    "created wheel for ",
    "stored in directory:",
    "preparing metadata ",
    "defaulting to user installation",
    "platform ",
    "rootdir:",
    "plugins:",
    "collected ",
)

# Keywords that indicate a line is important debugging evidence
_SIGNAL_KEYWORDS = (
    "traceback",
    "error",
    "exception",
    "failed",
    "import",
    "module",
    "conflict",
    "incompatible",
    "file \"",
    ".py:",
    "e   ",
)

# Regex patterns to find Python exceptions, package versions, and file paths
_EXCEPTION_RE = re.compile(
    r"^(?:E\s+)?([A-Za-z_][A-Za-z0-9_]*(?:Error|Exception|Warning|Impossible)):\s*(.+)$"
)
_PKG_VERSION_RE = re.compile(r"\b([A-Za-z][A-Za-z0-9_.-]{1,50})==([0-9][A-Za-z0-9_.-]*)\b")
_IMPORT_PKG_RE = re.compile(
    r"(?:cannot import name ['\"][^'\"]+['\"] from ['\"]([A-Za-z0-9_]+)['\"]"
    r"|No module named ['\"]([A-Za-z0-9_]+)(?:\.[A-Za-z0-9_]+)?['\"])"
)
_FILE_LINE_RE = re.compile(
    r"((?:[A-Za-z]:)?[A-Za-z0-9_./\\-]+\.py:\d+|File \"[^\"]+\", line \d+)"
)
_ABS_PATH_RE = re.compile(
    r"(?:[A-Za-z]:[\\/]|[\\/])(?:[^\s'\":()]+[\\/])?([^/\\\s'\":()]+\.py)"
)
_HEX_ADDR_RE = re.compile(r"0x[0-9a-fA-F]+")
_TIMING_RE = re.compile(r"\b\d+\.\d+s\b")


def _is_noise_line(line: str) -> bool:
    """Return True if a line is repetitive pip/pytest clutter."""
    stripped = line.strip()
    if not stripped:
        return True
    lower = stripped.lower()
    if lower.startswith(_NOISE_PREFIXES):
        return True
    # Pure visual divider lines like "========" or "--------"
    if len(stripped) >= 4 and len(set(stripped)) == 1 and stripped[0] in "=-_*":
        return True
    return False


def _normalize_for_signature(text: str) -> str:
    """Remove machine-specific paths, hex addresses, and timings before hashing."""
    cleaned = text.strip()
    # Keep only the Python filename so Windows and Linux produce the same signature
    cleaned = _ABS_PATH_RE.sub(r"\1", cleaned)
    cleaned = _HEX_ADDR_RE.sub("<ADDR>", cleaned)
    cleaned = _TIMING_RE.sub("<TIME>", cleaned)
    # Remove trailing parenthetical file paths like "(__init__.py)" or "(C:\...\__init__.py)"
    cleaned = re.sub(r"\s*\([^)]*\.py\)\s*$", "", cleaned)
    cleaned = " ".join(cleaned.lower().split())
    return cleaned


def generate_error_signature(
    error_type: str,
    error_message: str,
    primary_location: str = "",
) -> str:
    """Generate a stable 12-char fingerprint for an error (e.g. 'err_7f3a91c04b21')."""
    normalized_parts = [
        _normalize_for_signature(error_type),
        _normalize_for_signature(error_message),
        _normalize_for_signature(primary_location),
    ]
    payload = "|".join(normalized_parts)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
    return f"err_{digest}"


def is_repeated_error(current_signature: str, previous_signatures: list[str]) -> bool:
    """Return True if the exact same error signature has already occurred before.

    Enforces the non-negotiable Package Patrol stop rule:
    stop immediately when the same error signature repeats twice.
    """
    if not current_signature or current_signature.startswith("err_empty"):
        return False
    return current_signature in previous_signatures


def _extract_packages(lines: list[str]) -> list[dict[str, str | None]]:
    """Find package names and versions mentioned in the log."""
    found: dict[str, str | None] = {}
    for line in lines:
        for pkg, ver in _PKG_VERSION_RE.findall(line):
            found[pkg.lower()] = ver
        for m in _IMPORT_PKG_RE.finditer(line):
            pkg = (m.group(1) or m.group(2) or "").lower()
            if pkg and pkg not in found:
                found[pkg] = None
    return [{"name": name, "version": ver} for name, ver in sorted(found.items())]


def _extract_primary_error(lines: list[str]) -> tuple[str, str]:
    """Scan bottom-up for the main exception type and message."""
    for line in reversed(lines):
        match = _EXCEPTION_RE.match(line.strip())
        if match:
            return match.group(1), match.group(2).strip()

    # Fallback: look for pip/CI lines starting with ERROR: or FAILED
    for line in reversed(lines):
        stripped = line.strip()
        if stripped.startswith(("ERROR:", "ERROR ", "FAILED ")):
            return "BuildError", stripped

    return "UnknownError", "No explicit exception line found in build log."


def compact_build_log(
    raw_log: str | None,
    max_chars: int = 3500,
    save_raw_to: str | Path | None = None,
) -> dict[str, Any]:
    """Compact a raw build/test log into a clean, bounded dictionary.

    Parameters:
        raw_log: Full untouched stdout/stderr text from the backend sandbox.
        max_chars: Maximum character length allowed for 'compact_text'.
        save_raw_to: Optional file path where the original raw log is saved for audit.
    """
    raw_text = "" if raw_log is None else str(raw_log)
    saved_path_str: str | None = None

    if save_raw_to is not None:
        audit_path = Path(save_raw_to)
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        audit_path.write_text(raw_text, encoding="utf-8")
        saved_path_str = str(audit_path)

    if not raw_text.strip():
        return {
            "status": "empty_log",
            "error_type": "EmptyLog",
            "error_message": "No build log content provided.",
            "error_signature": "err_empty_log",
            "primary_location": "",
            "packages_detected": [],
            "failing_tests": [],
            "key_lines": [],
            "compact_text": "",
            "raw_log_saved_at": saved_path_str,
            "stats": {
                "original_lines": 0,
                "original_chars": 0,
                "compacted_chars": 0,
                "reduction_percent": 0.0,
                "truncated": False,
            },
        }

    all_lines = raw_text.splitlines()
    error_type, error_message = _extract_primary_error(all_lines)
    packages_detected = _extract_packages(all_lines)

    # Filter out noise and deduplicate consecutive identical lines
    signal_lines: list[str] = []
    failing_tests: list[str] = []
    file_locations: list[str] = []
    last_kept = ""

    for line in all_lines:
        if _is_noise_line(line):
            continue
        stripped = line.strip()
        if stripped == last_kept:
            continue

        lower = stripped.lower()
        if stripped.startswith(("FAILED ", "ERROR collecting ")):
            failing_tests.append(stripped)

        loc_match = _FILE_LINE_RE.search(stripped)
        if loc_match:
            file_locations.append(loc_match.group(1))

        if any(kw in lower for kw in _SIGNAL_KEYWORDS) or _EXCEPTION_RE.match(stripped):
            signal_lines.append(stripped)
            last_kept = stripped

    # If the log had non-standard wording and signal_lines stayed empty, keep last 15 clean lines
    if not signal_lines:
        signal_lines = [ln.strip() for ln in all_lines if not _is_noise_line(ln)][-15:]

    primary_location = file_locations[-1] if file_locations else ""
    error_signature = generate_error_signature(error_type, error_message, primary_location)

    # Build bounded compact_text, ALWAYS preserving the final error lines at the bottom
    compact_text = "\n".join(signal_lines)
    truncated = False
    if len(compact_text) > max_chars:
        truncated = True
        notice = "...[earlier log lines truncated to fit context budget]...\n"
        keep_budget = max(100, max_chars - len(notice))
        compact_text = notice + compact_text[-keep_budget:]

    orig_chars = len(raw_text)
    comp_chars = len(compact_text)
    reduction = round((1 - (comp_chars / orig_chars)) * 100, 1) if orig_chars > 0 else 0.0

    return {
        "status": "ok",
        "error_type": error_type,
        "error_message": error_message,
        "error_signature": error_signature,
        "primary_location": primary_location,
        "packages_detected": packages_detected,
        "failing_tests": failing_tests,
        "key_lines": signal_lines[-20:],
        "compact_text": compact_text,
        "raw_log_saved_at": saved_path_str,
        "stats": {
            "original_lines": len(all_lines),
            "original_chars": orig_chars,
            "compacted_chars": comp_chars,
            "reduction_percent": reduction,
            "truncated": truncated,
        },
    }