def detonate(package_name: str, package_version: str) -> dict:
    return {
        "status": "NOT_TESTED",
        "package_name": package_name,
        "package_version": package_version,
        "suspicious": None,
        "quarantine": False,
        "file_access_events": [],
        "network_access_events": [],
        "observed_only": True,
        "reason": (
            "Package artifact and project source were not supplied. "
            "No package code was executed."
        ),
    }
