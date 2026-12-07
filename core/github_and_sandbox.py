"""GitHub repo connector (public/private + PRs) and isolated runtime sandbox."""

from __future__ import annotations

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

# Runs inside a disposable subprocess to catch real file reads & network calls
_DETONATION_PROBE = r"""
import importlib, json, sys
events = {"files_read": [], "files_written": [], "network_attempts": []}
def _hook(event, args):
    if event == "open" and args:
        path = str(args[0])
        mode = str(args[1]) if len(args) > 1 and args[1] else "r"
        bucket = "files_written" if any(m in mode for m in ("w", "a", "x", "+")) else "files_read"
        events[bucket].append(path)
    elif event in ("socket.connect", "urllib.Request"):
        events["network_attempts"].append(f"{event}:{args[0] if args else ''}")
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
    """Isolated temporary workspace for safe package installs, pytest, and detonation."""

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
        events = {"files_read": [], "files_written": [], "network_attempts": []}
        for line in proc.stdout.splitlines():
            if line.startswith("__TELEMETRY__"):
                events = json.loads(line.removeprefix("__TELEMETRY__"))
                break

        canary = [f for f in events["files_read"] + events["files_written"] if ".env.canary" in f.lower()]
        verdict = "quarantine" if (canary or events["network_attempts"]) else "safe"
        return {
            "package": package_name,
            "verdict": verdict,
            "canary_touched": canary,
            "network_attempts": events["network_attempts"][:10],
        }