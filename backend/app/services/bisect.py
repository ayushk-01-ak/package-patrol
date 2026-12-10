def bisect(run_id: str, package_name: str, failing_version: str) -> dict:
    return {
        "status": "NOT_TESTED",
        "run_id": run_id,
        "package_name": package_name,
        "failing_version": failing_version,
        "winner": None,
        "candidate_outcomes": [],
        "confidence": "none",
        "reason": (
            "Project source and a test command were not supplied. "
            "Candidate versions were not tested."
        ),
    }
