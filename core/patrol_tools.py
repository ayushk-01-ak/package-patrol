"""Core Package Patrol analysis engines: Scanner, Compactor, Bisect, and Memory."""

from __future__ import annotations

import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys
import tomllib
from typing import Any, Callable
import urllib.error
import urllib.request

from packaging.requirements import InvalidRequirement, Requirement
from packaging.version import InvalidVersion, Version
import yaml

POPULAR_PACKAGES = (
    "requests", "numpy", "pandas", "flask", "django", "fastapi", "pydantic",
    "pytest", "scipy", "torch", "urllib3", "boto3", "cryptography", "pyyaml",
    "pillow", "sqlalchemy", "httpx", "aiohttp", "beautifulsoup4", "scikit-learn",
    "packaging", "click", "uvicorn", "celery", "redis",
)
IMPORT_TO_PYPI = {
    "yaml": "pyyaml", "pil": "pillow", "cv2": "opencv-python",
    "sklearn": "scikit-learn", "bs4": "beautifulsoup4", "dotenv": "python-dotenv",
}
_ERROR_LINE_RE = re.compile(
    r"(Traceback|Error:|Exception:|FAILED|^\s*E\s+|ResolutionImpossible|ImportError|ModuleNotFoundError|AssertionError)"
)


def normalize_pkg(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name.strip()).lower()


def load_policy(path: Path = Path("config.yaml")) -> dict[str, Any]:
    defaults = {
        "test_command": "pytest -q",
        "retry_budget": {"max_attempts": 3, "max_same_error": 2},
        "allow_actions": ["pin", "upgrade_cve", "add_missing", "remove_unused", "open_pr"],
    }
    if not path.exists():
        return defaults
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {**defaults, **raw} if isinstance(raw, dict) else defaults


# --- 1. Context Engineering: Log Compactor ---

def compact_build_log(raw_log: str, max_lines: int = 25) -> dict[str, Any]:
    """Shrink noisy CI/pytest logs into key failing lines + deterministic error_signature."""
    lines = [ln.rstrip() for ln in (raw_log or "").splitlines() if ln.strip()]
    if not lines:
        return {"original_lines": 0, "compacted_lines": 0, "error_signature": "err_empty", "compacted_log": ""}

    key_lines = [ln for ln in lines if _ERROR_LINE_RE.search(ln)] or lines[-10:]
    trimmed = key_lines[-max_lines:]
    normalized = "\n".join(re.sub(r"([A-Za-z]:\\|/)[^\s:]+", "<path>", ln) for ln in trimmed[-5:])
    sig = "err_" + hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:12]

    return {
        "original_lines": len(lines),
        "compacted_lines": len(trimmed),
        "error_signature": sig,
        "compacted_log": "\n".join(trimmed),
    }


# --- 2. Full-Repo 8-Point Scanner ---

def _edit_distance(a: str, b: str) -> int:
    """Damerau-Levenshtein distance (catches adjacent swaps like reqeusts -> requests)."""
    if abs(len(a) - len(b)) > 2:
        return 3
    la, lb = len(a), len(b)
    dp = [[0] * (lb + 1) for _ in range(la + 1)]
    for i in range(la + 1):
        dp[i][0] = i
    for j in range(lb + 1):
        dp[0][j] = j
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                dp[i][j] = min(dp[i][j], dp[i - 2][j - 2] + 1)
    return dp[la][lb]


def check_typosquat(name: str) -> str | None:
    norm = normalize_pkg(name)
    if norm in POPULAR_PACKAGES or len(norm) < 4:
        return None
    return next((p for p in POPULAR_PACKAGES if _edit_distance(norm, p) == 1), None)


def parse_dependencies(repo_dir: Path) -> list[dict[str, Any]]:
    deps: dict[str, dict[str, Any]] = {}
    sources: list[tuple[str, list[str]]] = []

    req_file = repo_dir / "requirements.txt"
    if req_file.exists():
        sources.append(("requirements.txt", req_file.read_text(encoding="utf-8", errors="ignore").splitlines()))

    pyproject = repo_dir / "pyproject.toml"
    if pyproject.exists():
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
            sources.append(("pyproject.toml", [str(x) for x in data.get("project", {}).get("dependencies", [])]))
        except (OSError, tomllib.TOMLDecodeError):
            pass

    for src, raw_lines in sources:
        for raw in raw_lines:
            line = raw.split("#", 1)[0].strip()
            if not line or line.startswith(("-", "git+", "http")):
                continue
            try:
                req = Requirement(line)
            except InvalidRequirement:
                continue
            pinned = next((s.version for s in req.specifier if s.operator == "=="), None)
            pkg = normalize_pkg(req.name)
            deps.setdefault(pkg, {"name": pkg, "raw": line, "version": pinned, "is_pinned": pinned is not None, "source": src})
    return list(deps.values())


def scan_ast_imports(repo_dir: Path, deps: list[dict[str, Any]]) -> dict[str, Any]:
    stdlib = set(getattr(sys, "stdlib_module_names", ()))
    local = {p.stem for p in repo_dir.glob("*.py")} | {p.name for p in repo_dir.iterdir() if p.is_dir()}
    blast: dict[str, list[str]] = {}

    for py in repo_dir.rglob("*.py"):
        if any(p in (".venv", "venv", ".git", "__pycache__") for p in py.parts):
            continue
        try:
            tree = ast.parse(py.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        rel = py.relative_to(repo_dir).as_posix()
        for node in ast.walk(tree):
            mod = None
            if isinstance(node, ast.Import) and node.names:
                mod = node.names[0].name.split(".")[0]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                mod = node.module.split(".")[0]
            if mod and mod not in stdlib and mod not in local:
                pkg = normalize_pkg(IMPORT_TO_PYPI.get(mod.lower(), mod))
                blast.setdefault(pkg, [])
                if rel not in blast[pkg]:
                    blast[pkg].append(rel)

    declared = {d["name"] for d in deps}
    cli_tools = {"pytest", "pip", "setuptools", "wheel", "uvicorn", "gunicorn"}
    return {
        "blast_radius": blast,
        "unused": sorted(declared - set(blast) - cli_tools),
        "missing": sorted(set(blast) - declared - cli_tools),
    }


def _query_osv(deps: list[dict[str, Any]], urlopen_fn: Callable[..., Any]) -> list[dict[str, Any]]:
    pinned = [d for d in deps if d["version"]]
    if not pinned:
        return []
    payload = {"queries": [{"package": {"name": d["name"], "ecosystem": "PyPI"}, "version": d["version"]} for d in pinned]}
    req = urllib.request.Request(
        "https://api.osv.dev/v1/querybatch",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "PackagePatrol/1.0"},
        method="POST",
    )
    try:
        with urlopen_fn(req, timeout=15) as resp:
            results = json.loads(resp.read().decode()).get("results", [])
    except Exception:
        return []
    out = []
    for dep, res in zip(pinned, results):
        vulns = res.get("vulns") or []
        if vulns:
            out.append({"package": dep["name"], "version": dep["version"], "cves": [v.get("id", "CVE") for v in vulns[:4]]})
    return out


def _query_pypi(name: str, version: str | None, urlopen_fn: Callable[..., Any]) -> dict[str, Any]:
    req = urllib.request.Request(f"https://pypi.org/pypi/{name}/json", headers={"User-Agent": "PackagePatrol/1.0"})
    try:
        with urlopen_fn(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return {"exists": exc.code != 404, "yanked": False, "latest": None}
    except Exception:
        return {"exists": True, "yanked": False, "latest": None}
    files = (data.get("releases") or {}).get(version, []) if version else []
    return {
        "exists": True,
        "yanked": bool(files) and all(bool(f.get("yanked")) for f in files),
        "latest": (data.get("info") or {}).get("version"),
    }


def scan_repository(
    repo_dir: Path,
    check_live_apis: bool = True,
    urlopen_fn: Callable[..., Any] = urllib.request.urlopen,
) -> dict[str, Any]:
    """Run full-repo audit and compute a 0-100 Repo Health Score."""
    deps = parse_dependencies(repo_dir)
    ast_info = scan_ast_imports(repo_dir, deps)
    issues: list[dict[str, Any]] = []

    for d in deps:
        name, ver = d["name"], d["version"]
        if not d["is_pinned"]:
            issues.append({"severity": "medium", "category": "unpinned_dependency", "package": name, "detail": f"{d['raw']} has no exact '==' pin.", "action": "pin"})
        if lookalike := check_typosquat(name):
            issues.append({"severity": "critical", "category": "typosquatting_risk", "package": name, "detail": f"'{name}' looks like typosquat of '{lookalike}'.", "action": "quarantine"})
        if check_live_apis:
            meta = _query_pypi(name, ver, urlopen_fn)
            if not meta["exists"]:
                issues.append({"severity": "critical", "category": "nonexistent_package", "package": name, "detail": f"'{name}' does not exist on PyPI (possible slopsquatting).", "action": "quarantine"})
            elif meta["yanked"]:
                issues.append({"severity": "high", "category": "yanked_release", "package": name, "detail": f"{name}=={ver} was yanked on PyPI.", "action": "pin"})

    if check_live_apis:
        for cve in _query_osv(deps, urlopen_fn):
            issues.append({"severity": "critical", "category": "known_cve", "package": cve["package"], "detail": f"{cve['package']}=={cve['version']} has CVEs: {', '.join(cve['cves'])}.", "action": "upgrade_cve"})

    for pkg in ast_info["unused"]:
        issues.append({"severity": "low", "category": "unused_dependency", "package": pkg, "detail": f"'{pkg}' declared but never imported.", "action": "remove_unused"})
    for pkg in ast_info["missing"]:
        issues.append({"severity": "high", "category": "missing_dependency", "package": pkg, "detail": f"'{pkg}' imported in {ast_info['blast_radius'][pkg][:2]} but missing from deps.", "action": "add_missing"})

    penalties = {"critical": 25, "high": 15, "medium": 8, "low": 4}
    score = max(0, 100 - sum(penalties.get(i["severity"], 5) for i in issues))
    grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "F"

    return {
        "health_score": score,
        "grade": grade,
        "dependency_count": len(deps),
        "issue_count": len(issues),
        "issues": issues,
        "blast_radius": ast_info["blast_radius"],
    }


# --- 3. Real Binary-Search Bisect & Requirements Updater ---

def fetch_pypi_versions(package_name: str, limit: int = 12) -> list[str]:
    req = urllib.request.Request(f"https://pypi.org/pypi/{package_name}/json", headers={"User-Agent": "PackagePatrol/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            releases = json.loads(resp.read().decode()).get("releases", {})
    except Exception:
        return []
    valid = []
    for ver_str, files in releases.items():
        if not files or all(bool(f.get("yanked")) for f in files):
            continue
        try:
            ver = Version(ver_str)
            if not ver.is_prerelease and not ver.is_devrelease:
                valid.append((ver, ver_str))
        except InvalidVersion:
            continue
    valid.sort(key=lambda x: x[0])
    return [v for _, v in valid[-limit:]]


def binary_search_versions(versions: list[str], test_fn: Callable[[str], dict[str, Any]]) -> dict[str, Any]:
    """O(log N) binary search over oldest -> newest versions."""
    low, high = 0, len(versions) - 1
    last_good, first_bad, trace = None, None, []
    while low <= high:
        mid = (low + high) // 2
        ver = versions[mid]
        res = test_fn(ver)
        ok = bool(res.get("passed", res.get("exit_code") == 0))
        trace.append({"version": ver, "result": "pass" if ok else "fail", "duration_ms": res.get("duration_ms")})
        if ok:
            last_good = ver
            low = mid + 1
        else:
            first_bad = ver
            high = mid - 1
    arrows = " -> ".join(f"v{t['version']} {t['result']}" for t in trace)
    return {
        "last_known_good_version": last_good,
        "first_bad_version": first_bad,
        "steps_taken": len(trace),
        "trace": trace,
        "trace_summary": f"{arrows} => last good = {last_good}" if last_good else f"{arrows} => none passed",
    }


def apply_requirement_change(repo_dir: Path, action: str, package: str, version: str = "") -> Path:
    req_path = repo_dir / "requirements.txt"
    lines = req_path.read_text(encoding="utf-8").splitlines() if req_path.exists() else []
    target = normalize_pkg(package)
    out, replaced = [], False
    for ln in lines:
        match = re.match(r"^\s*([A-Za-z0-9_.-]+)", ln.split("#", 1)[0])
        if match and normalize_pkg(match.group(1)) == target:
            replaced = True
            if action == "remove_unused":
                continue
            out.append(f"{package}=={version}" if version else package)
        else:
            out.append(ln)
    if not replaced and action in ("pin", "upgrade_cve", "add_missing"):
        out.append(f"{package}=={version}" if version else package)
    req_path.write_text("\n".join(out).rstrip() + ("\n" if out else ""), encoding="utf-8")
    return req_path


# --- 4. Persistent Memory ---

class PatrolMemory:
    """Remembers quarantined packages and verified past fixes across runs."""

    def __init__(self, path: str | Path = "data/memory.json") -> None:
        self.path = Path(path)

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"quarantined": {}, "known_fixes": {}}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"quarantined": {}, "known_fixes": {}}

    def _save(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def record_quarantine(self, package: str, version: str, reason: str) -> None:
        data = self._load()
        key = f"{normalize_pkg(package)}=={version or 'any'}"
        data["quarantined"][key] = {"reason": reason, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self._save(data)

    def check_quarantine(self, package: str, version: str = "") -> dict[str, Any] | None:
        q = self._load()["quarantined"]
        pkg = normalize_pkg(package)
        return q.get(f"{pkg}=={version}") or q.get(f"{pkg}==any")

    def record_fix(self, package: str, error_sig: str, action: str, version: str = "") -> None:
        data = self._load()
        key = f"{normalize_pkg(package)}::{error_sig}"
        data["known_fixes"][key] = {"action": action, "version": version, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self._save(data)

    def lookup_fix(self, package: str, error_sig: str) -> dict[str, Any] | None:
        return self._load()["known_fixes"].get(f"{normalize_pkg(package)}::{error_sig}")