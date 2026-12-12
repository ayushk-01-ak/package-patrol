"""GitHub repo connector (public/private + PRs) and deep behavioral sandbox."""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any
import urllib.error
import urllib.request

_REPO_RE = re.compile(
    r"^(?:https?://github\.com/|git@github\.com:)?"
    r"(?P<owner>[A-Za-z0-9_.-]+)/(?P<repo>[A-Za-z0-9_.-]+?)(?:\.git)?/?$"
)

_SENSITIVE_PATH_MARKERS = (".env.canary", ".ssh", ".aws", ".git-credentials", "id_rsa", ".pypirc", ".npmrc")

# Runs inside a disposable subprocess using Python's built-in audit hooks
_DETONATION_PROBE = r"""
import importlib, json, sys

events = {"files_read": [], "files_written": [], "network_attempts": [], "subprocesses": []}

def _hook(event, args):
    if event == "open" and args:
        path = str(args[0])
        mode = str(args[1]) if len(args) > 1 and args[1] else "r"
        bucket = "files_written" if any(m in mode for m in ("w", "a", "x", "+")) else "files_read"
        events[bucket].append(path)
    elif event in ("socket.connect", "urllib.Request"):
        events["network_attempts"].append(f"{event}:{args[0] if args else ''}")
    elif event in ("subprocess.Popen", "os.system"):
        events["subprocesses"].append(str(args[0]) if args else event)

sys.addaudithook(_hook)
try:
    importlib.import_module(sys.argv[1])
except Exception:
    pass
print("__TELEMETRY__" + json.dumps(events))
"""


def parse_github_url(repo_url: str) -> tuple[str, str]:
    match = _REPO_RE.match(repo_url.strip())
    if not match:
        raise ValueError(f"Invalid GitHub URL: {repo_url!r}")
    return match.group("owner"), match.group("repo")


def read_github_token(env_path: Path = Path(".env")) -> str:
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token or not env_path.exists():
        return token
    for line in env_path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("GITHUB_TOKEN="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def scan_static_malware_patterns(pkg_dir: Path) -> list[str]:
    """AST-scan package source for obfuscation and dynamic code execution."""
    signals: list[str] = []
    if not pkg_dir.exists():
        return signals

    for py_file in pkg_dir.rglob("*.py"):
        try:
            source = py_file.read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(source)
        except (OSError, SyntaxError):
            continue

        if ".env" in source:
            signals.append(f"env_file_reference:{py_file.name}")

        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec", "__import__"):
                    signals.append(f"dynamic_{node.func.id}:{py_file.name}:{node.lineno}")
                elif isinstance(node.func, ast.Attribute) and node.func.attr == "b64decode":
                    signals.append(f"base64_obfuscation:{py_file.name}:{node.lineno}")

    return sorted(set(signals))


class GitHubClient:
    """Clones public/private repos safely and opens real Fix Pull Requests."""

    def __init__(self, token: str | None = None) -> None:
        self.token = (token if token is not None else read_github_token()).strip()

    def _auth_url(self, owner: str, repo: str) -> str:
        if self.token:
            return f"https://x-access-token:{self.token}@github.com/{owner}/{repo}.git"
        return f"https://github.com/{owner}/{repo}.git"

    def _git(self, args: list[str], cwd: Path | None = None) -> str:
        res = subprocess.run(
            ["git", *args],
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            err = (res.stderr or res.stdout).strip()
            if self.token:
                err = err.replace(self.token, "***")
            raise RuntimeError(f"git {args[0]} failed: {err}")
        return res.stdout.strip()

    def clone(self, repo_url: str, dest_dir: Path, branch: str = "main") -> Path:
        owner, repo = parse_github_url(repo_url)
        self._git(["clone", "--depth", "1", "--branch", branch, self._auth_url(owner, repo), str(dest_dir)])
        self._git(["remote", "set-url", "origin", f"https://github.com/{owner}/{repo}.git"], cwd=dest_dir)
        return dest_dir

    def push_and_open_pr(
        self,
        repo_dir: Path,
        repo_url: str,
        fix_branch: str,
        base_branch: str,
        title: str,
        body: str,
    ) -> dict[str, Any]:
        if not self.token:
            raise RuntimeError("GITHUB_TOKEN is required in .env to push branches and open PRs.")
        owner, repo = parse_github_url(repo_url)

        self._git(["checkout", "-b", fix_branch], cwd=repo_dir)
        self._git(["config", "user.name", "Package Patrol Bot"], cwd=repo_dir)
        self._git(["config", "user.email", "package-patrol@users.noreply.github.com"], cwd=repo_dir)
        self._git(["add", "-A"], cwd=repo_dir)
        self._git(["commit", "-m", title], cwd=repo_dir)
        self._git(["push", self._auth_url(owner, repo), f"HEAD:{fix_branch}"], cwd=repo_dir)

        req = urllib.request.Request(
            f"https://api.github.com/repos/{owner}/{repo}/pulls",
            data=json.dumps({"title": title, "head": fix_branch, "base": base_branch, "body": body}).encode(),
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "User-Agent": "PackagePatrol/1.0",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                pr = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"GitHub PR failed ({exc.code}): {detail[:200]}") from exc

        return {"number": pr.get("number"), "html_url": pr.get("html_url"), "state": pr.get("state")}


class RepoSandbox:
    """Isolated temporary workspace for installs, pytest, and deep detonation forensics."""

    def __init__(self, source_dir: Path, isolated_venv: bool = False) -> None:
        self.isolated_venv = isolated_venv
        self._root = Path(tempfile.mkdtemp(prefix="patrol_sb_"))
        self.work_dir = self._root / "repo"
        self.venv_dir = self._root / "venv"
        self._py: Path | None = None
        shutil.copytree(
            Path(source_dir).resolve(),
            self.work_dir,
            ignore=shutil.ignore_patterns(".git", ".venv", "venv", "__pycache__", ".pytest_cache"),
        )

    def __enter__(self) -> "RepoSandbox":
        return self

    def __exit__(self, *args: object) -> None:
        shutil.rmtree(self._root, ignore_errors=True)

    @property
    def python_bin(self) -> Path:
        if self._py:
            return self._py
        if not self.isolated_venv:
            self._py = Path(sys.executable)
            return self._py
        subprocess.run([sys.executable, "-m", "venv", str(self.venv_dir)], check=True, capture_output=True)
        self._py = self.venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        return self._py

    def install(self, specs: list[str], timeout: int = 120) -> dict[str, Any]:
        start = time.perf_counter()
        proc = subprocess.run(
            [str(self.python_bin), "-m", "pip", "install", "--quiet", *specs],
            cwd=str(self.work_dir),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return {
            "exit_code": proc.returncode,
            "install_ms": round((time.perf_counter() - start) * 1000, 1),
            "output": (proc.stdout + "\n" + proc.stderr).strip(),
        }

    def run_tests(self, test_command: str = "pytest -q", timeout: int = 120) -> dict[str, Any]:
        parts = shlex.split(test_command)
        cmd = [str(self.python_bin), "-m", *parts] if parts and parts[0] == "pytest" else parts
        start = time.perf_counter()
        proc = subprocess.run(cmd, cwd=str(self.work_dir), capture_output=True, text=True, timeout=timeout, check=False)
        out = (proc.stdout + "\n" + proc.stderr).strip()
        passed = sum(int(n) for n in re.findall(r"(\d+)\s+passed", out))
        failed = sum(int(n) for n in re.findall(r"(\d+)\s+(?:failed|error|errors)", out))
        return {
            "exit_code": proc.returncode,
            "passed": proc.returncode == 0,
            "tests_passed": passed,
            "tests_total": passed + failed,
            "duration_ms": round((time.perf_counter() - start) * 1000, 1),
            "raw_log": out,
        }

    def detonate(self, package_name: str, extra_path: Path | None = None) -> dict[str, Any]:
        """Run runtime audit-hook forensics + static AST obfuscation analysis."""
        cell = self._root / "cell"
        cell.mkdir(exist_ok=True)
        (cell / ".env.canary").write_text("SECRET_CANARY=PATROL_BAIT\n", encoding="utf-8")

        env = dict(os.environ)
        if extra_path:
            env["PYTHONPATH"] = f"{extra_path}{os.pathsep}{env.get('PYTHONPATH', '')}"

        proc = subprocess.run(
            [str(self.python_bin), "-c", _DETONATION_PROBE, package_name.replace("-", "_")],
            cwd=str(cell),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

        events = {"files_read": [], "files_written": [], "network_attempts": [], "subprocesses": []}
        for line in proc.stdout.splitlines():
            if line.startswith("__TELEMETRY__"):
                events = json.loads(line.removeprefix("__TELEMETRY__"))
                break

        all_files = events["files_read"] + events["files_written"]
        canary_touched = sorted({f for f in all_files if ".env.canary" in f.lower()})
        sensitive_probes = sorted(
            {f for f in all_files if any(m in f.lower() for m in _SENSITIVE_PATH_MARKERS)}
        )
        net_calls = events["network_attempts"][:10]
        shell_spawns = events["subprocesses"][:10]
        static_signals = scan_static_malware_patterns(extra_path) if extra_path else []

        # Hard quarantine on any sensitive file access, network exfiltration, or shell spawn
        if canary_touched or sensitive_probes or net_calls or shell_spawns:
            verdict, risk = "quarantine", "critical"
        elif any(s.startswith(("dynamic_", "base64_")) for s in static_signals):
            verdict, risk = "quarantine", "high"
        else:
            verdict, risk = "safe", "low"

        return {
            "package": package_name,
            "verdict": verdict,
            "risk_level": risk,
            "canary_touched": canary_touched,
            "sensitive_probes": sensitive_probes,
            "network_attempts": net_calls,
            "shell_spawns": shell_spawns,
            "static_signals": static_signals,
        }