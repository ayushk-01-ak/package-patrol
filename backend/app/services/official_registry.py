import json
import re
import urllib.parse
import urllib.request
import urllib.error
from typing import Any

from backend.app.config import get_settings


PACKAGE_NAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?$")


class OfficialRegistryError(RuntimeError):
    pass


def get_package_metadata(package_name: str) -> dict[str, Any]:
    if not isinstance(package_name, str) or not PACKAGE_NAME_RE.fullmatch(package_name):
        raise ValueError("Invalid package name")
    settings = get_settings()
    base_url = settings.official_registry_url.rstrip("/")
    url = f"{base_url}/{urllib.parse.quote(package_name, safe='')}/json"
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "Package-Patrol/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise OfficialRegistryError(f"Official registry lookup failed: {error}") from error

    info = payload.get("info", {})
    releases = payload.get("releases", {})
    if not isinstance(info, dict) or not isinstance(releases, dict):
        raise OfficialRegistryError("Official registry returned an invalid package metadata document")
    return {
        "mode": "OFFICIAL",
        "package_name": info.get("name") or package_name,
        "latest_version": info.get("version"),
        "versions": sorted(releases.keys()),
        "source": base_url,
    }


def get_version_artefacts(package_name: str, version: str) -> dict[str, Any]:
    metadata = get_package_metadata(package_name)
    if version not in metadata["versions"]:
        raise OfficialRegistryError("Version is not published in the official registry")
    settings = get_settings()
    base_url = settings.official_registry_url.rstrip("/")
    url = f"{base_url}/{urllib.parse.quote(package_name, safe='')}/{urllib.parse.quote(version, safe='')}/json"
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "Package-Patrol/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise OfficialRegistryError(f"Official registry lookup failed: {error}") from error
    urls = payload.get("urls", [])
    artefacts = []
    for item in urls if isinstance(urls, list) else []:
        if not isinstance(item, dict):
            continue
        artefacts.append({
            "filename": item.get("filename"),
            "url": item.get("url"),
            "sha256": item.get("digests", {}).get("sha256"),
            "size": item.get("size"),
        })
    return {
        "mode": "OFFICIAL",
        "package_name": package_name,
        "version": version,
        "artefacts": artefacts,
        "source": base_url,
    }
