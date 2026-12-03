"""Point agents.yaml at the commit you just pushed.

    git push
    python scripts/pin_commit.py

Sets framework.repo to this checkout's GitHub remote (as an https:// URL) and
framework.repo_sha to HEAD, editing only those two lines so the rest of the
file, comments included, is left alone. It refuses to pin a commit that isn't
on the remote yet, because the session clone would fail.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "agents.yaml"


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()


def https_url(remote: str) -> str:
    # git@github.com:owner/repo.git -> https://github.com/owner/repo.git
    m = re.fullmatch(r"(?:ssh://)?git@github\.com[:/](.+?)(?:\.git)?", remote)
    if m:
        return f"https://github.com/{m.group(1)}.git"
    m = re.fullmatch(r"https://(?:[^@/]+@)?github\.com/(.+?)(?:\.git)?/?", remote)
    if m:
        return f"https://github.com/{m.group(1)}.git"
    sys.exit(f"origin is {remote!r}; Managed Agents only clones https://github.com/... repositories")


def main() -> None:
    repo = https_url(git("remote", "get-url", "origin"))
    sha = git("rev-parse", "HEAD")

    git("fetch", "--quiet", "origin")
    if not git("branch", "--remotes", "--contains", sha):
        sys.exit(f"{sha} isn't on origin yet. Push it first, then rerun.")
    if git("status", "--porcelain", "--untracked-files=no"):
        print("note: you have uncommitted changes; they won't be in the pinned commit", file=sys.stderr)

    text = SPEC.read_text()
    # The value, plus the template's "# CHANGE ME" note if it is still there.
    value = r"\S+(?:[ \t]+#[ \t]*CHANGE ME.*)?"
    text, n_repo = re.subn(rf"(?m)^([ \t]+repo:[ \t]*){value}", lambda m: m.group(1) + repo, text, count=1)
    text, n_sha = re.subn(rf"(?m)^([ \t]+repo_sha:[ \t]*){value}", lambda m: m.group(1) + sha, text, count=1)
    if not (n_repo and n_sha):
        sys.exit(f"couldn't find framework.repo and framework.repo_sha in {SPEC.name}")
    SPEC.write_text(text)
    print(f"{SPEC.name}: repo {repo}\n{' ' * len(SPEC.name)}  repo_sha {sha}")


if __name__ == "__main__":
    main()
