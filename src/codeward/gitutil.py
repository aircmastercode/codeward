"""Thin git wrapper used to make scans diff-aware.

CodeWard's whole value is checking *what the AI just added*, so by default we
only look at changed lines. We shell out to `git` (already required to commit)
rather than taking a libgit2 dependency.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path


class GitError(RuntimeError):
    pass


def is_git_repo(root: Path) -> bool:
    try:
        out = _git(root, "rev-parse", "--is-inside-work-tree")
        return out.strip() == "true"
    except GitError:
        return False


def _git(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:  # git not installed
        raise GitError("git executable not found") from exc
    if result.returncode != 0:
        raise GitError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout


@dataclass
class Hunk:
    """A contiguous block of added lines in a file."""

    file: str
    start_line: int  # line number in the new file of the first added line
    added_lines: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(self.added_lines)


@dataclass
class DiffResult:
    files: list[str] = field(default_factory=list)
    # file -> list of (new_line_number, text) for added lines only
    added: dict[str, list[tuple[int, str]]] = field(default_factory=dict)

    def hunks(self) -> list[Hunk]:
        out: list[Hunk] = []
        for file, lines in self.added.items():
            if not lines:
                continue
            cur: Hunk | None = None
            prev: int | None = None
            for lineno, text in lines:
                if cur is None or prev is None or lineno != prev + 1:
                    cur = Hunk(file=file, start_line=lineno, added_lines=[text])
                    out.append(cur)
                else:
                    cur.added_lines.append(text)
                prev = lineno
        return out


def _diff_args(mode: str, base: str | None) -> list[str]:
    if mode == "staged":
        return ["diff", "--cached", "--unified=0", "--no-color"]
    if mode == "working":
        return ["diff", "HEAD", "--unified=0", "--no-color"]
    if mode == "range" and base:
        return ["diff", f"{base}...HEAD", "--unified=0", "--no-color"]
    raise GitError(f"unknown diff mode: {mode}")


def diff(root: Path, mode: str = "staged", base: str | None = None) -> DiffResult:
    """Parse `git diff` output into added lines per file.

    mode: "staged" (pre-commit), "working" (uncommitted vs HEAD), or
    "range" (base...HEAD, for CI).
    """
    raw = _git(root, *_diff_args(mode, base))
    return _parse_unified_diff(raw)


def _parse_unified_diff(raw: str) -> DiffResult:
    result = DiffResult()
    current_file: str | None = None
    new_line = 0
    for line in raw.splitlines():
        if line.startswith("diff --git"):
            current_file = None
            continue
        if line.startswith("+++ "):
            path = line[4:].strip()
            if path == "/dev/null":
                current_file = None
            else:
                # strip the "b/" prefix git adds
                current_file = path[2:] if path.startswith("b/") else path
                result.files.append(current_file)
                result.added.setdefault(current_file, [])
            continue
        if line.startswith("@@"):
            # @@ -a,b +c,d @@  -> c is the new-file start line
            try:
                plus = line.split("+", 1)[1]
                num = plus.split(",", 1)[0].split(" ", 1)[0]
                new_line = int(num)
            except (IndexError, ValueError):
                new_line = 0
            continue
        if current_file is None:
            continue
        if line.startswith("+") and not line.startswith("+++"):
            result.added[current_file].append((new_line, line[1:]))
            new_line += 1
        elif line.startswith("-") and not line.startswith("---"):
            # removed line: does not advance new-file counter
            continue
        elif line.startswith(" "):
            new_line += 1
    return result


def list_tracked_files(root: Path) -> list[str]:
    out = _git(root, "ls-files")
    return [f for f in out.splitlines() if f]
