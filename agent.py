"""Local project operations for Nova's development workspace."""
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile



ROOT = Path(__file__).resolve().parent
EXTENSIONS = {".lua", ".luau", ".py", ".json", ".md", ".txt", ".xml", ".rbxlx",
              ".toml", ".yaml", ".yml", ".js", ".ts", ".tsx", ".html", ".css", ".csv"}
IGNORED = {".git", ".venv", "node_modules", "__pycache__", ".idea", ".codex"}
MAX_FILE = 2_000_000

def digest(data):
    return hashlib.sha256(data).hexdigest()

def video_id(value):
    value = value.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return value
    match = re.search(r"(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|embed/)|youtu\.be/)([A-Za-z0-9_-]{11})", value)
    if not match:
        raise ValueError("Enter a valid YouTube video URL or ID.")
    return match[1]

class Project:
    def __init__(self, root, store, approve, learn=False):
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise ValueError("Choose an existing project folder.")
        self.key = str(self.root)
        self.store, self.approve = store, approve
        self.learn = learn

    def path(self, value):
        p = (self.root / value).resolve()
        if not p.is_relative_to(self.root) or p == self.root:
            raise ValueError("Use a file inside the selected project.")
        rel = p.relative_to(self.root)
        if any(part in IGNORED or part.startswith(".env") for part in rel.parts):
            raise ValueError("This file is excluded from project tools.")
        if p.suffix.lower() not in EXTENSIONS:
            raise ValueError("Unsupported text file type.")
        return p

    def files(self):
        count = 0
        for base, dirs, files in os.walk(self.root, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d not in IGNORED and not d.startswith("."))
            for name in sorted(files):
                if name.startswith("."):
                    continue
                p = Path(base) / name
                if p.suffix.lower() in EXTENSIONS and not p.is_symlink():
                    yield p
                    count += 1
                    if count >= 4000:
                        return

    def read(self, path):
        if "::" in path:
            place, logical = path.split("::", 1)
            p = self.path(place)
            if p.suffix.lower() != ".rbxlx" or not p.is_file():
                raise ValueError("Choose an XML Roblox place.")
            from roblox_place import read_script
            source = read_script(p, logical)
            return source.encode("utf-8"), source
        p = self.path(path)
        if not p.is_file() or p.stat().st_size > MAX_FILE:
            raise ValueError("File missing or exceeds the 2 MB text limit.")
        data = p.read_bytes()
        return data, data.decode("utf-8-sig")

    def call(self, name, args):
        if name == "project_tree":
            files = [str(p.relative_to(self.root)) for p in self.files()]
            return {"files": files[:800], "total_listed": len(files), "truncated": len(files) > 800}
        if name == "read_file":
            data, text = self.read(args["path"])
            start = max(0, int(args["offset"] or 0))
            return {"content": text[start:start+18000], "offset": start, "length": len(text), "hash": digest(data)}
        if name == "find_in_files":
            query = args["query"]
            if not query:
                raise ValueError("Enter search text.")
            hits = []
            for p in self.files():
                try:
                    if p.stat().st_size > MAX_FILE:
                        continue
                    for i, line in enumerate(p.read_text(encoding="utf-8-sig").splitlines(), 1):
                        if query.casefold() in line.casefold():
                            hits.append({"path": str(p.relative_to(self.root)), "line": i, "text": line[:350]})
                            if len(hits) >= 100:
                                return {"matches": hits, "truncated": True}
                except (UnicodeError, OSError):
                    continue
            return {"matches": hits, "truncated": False}
        if name == "write_file":
            p = self.path(args["path"])
            if p.suffix.lower() == ".rbxlx":
                raise ValueError("Edit individual scripts instead of replacing a place file.")
            before = p.read_bytes() if p.exists() else None
            if before is not None and len(before) > MAX_FILE:
                raise ValueError("File exceeds the text limit.")
            expected = digest(before) if before is not None else "new"
            if args["expected_hash"] != expected:
                raise ValueError("File changed or hash missing. Read it again before editing.")
            content = args["content"]
            if len(content.encode("utf-8")) > MAX_FILE:
                raise ValueError("Proposed file exceeds the text limit.")
            old = before.decode("utf-8-sig") if before is not None else ""
            diff = "".join(difflib.unified_diff(old.splitlines(keepends=True), content.splitlines(keepends=True),
                                                 fromfile=args["path"], tofile=args["path"]))
            if not self.approve("write", args["path"], diff or "(No text differences)"):
                return {"approved": False}
            current = p.read_bytes() if p.exists() else None
            if current != before:
                raise ValueError("File changed while waiting for approval. Read it again.")
            after = (b"\xef\xbb\xbf" if before and before.startswith(b"\xef\xbb\xbf") else b"") + content.encode("utf-8")
            p.parent.mkdir(parents=True, exist_ok=True)
            edit_id = self.store.save_edit(self.key, str(p.relative_to(self.root)), before, after)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
                    temporary = Path(f.name)
                    f.write(after)
                os.replace(temporary, p)
            except OSError:
                self.store.mark_undone(edit_id)
                raise
            finally:
                if temporary is not None and temporary.exists():
                    temporary.unlink()
            if self.learn:
                from storage import data_dir
                experience = data_dir() / "experience"
                experience.mkdir(parents=True, exist_ok=True)
                (experience / (digest(after) + p.suffix.lower())).write_bytes(after)
            return {"approved": True, "hash": digest(after)}
        if name == "run_check":
            kind, path = args["kind"], args["path"]
            if kind == "python_tests":
                cmd = [sys.executable, "-m", "unittest", "discover"]
            elif kind == "luau_analyze":
                p = self.path(path)
                if p.suffix.lower() not in {".lua", ".luau"}:
                    raise ValueError("Select a Lua or Luau file.")
                exe = shutil.which("luau-analyze")
                if not exe:
                    return {"error": "luau-analyze is not installed or on PATH."}
                cmd = [exe, str(p)]
            else:
                raise ValueError("Unknown check type.")
            if not self.approve("check", kind, " ".join(cmd)):
                return {"approved": False}
            try:
                result = subprocess.run(cmd, cwd=self.root, capture_output=True, text=True,
                                        errors="replace", timeout=90)
                return {"exit_code": result.returncode, "output": (result.stdout + result.stderr)[-12000:]}
            except subprocess.TimeoutExpired:
                return {"error": "Check timed out after 90 seconds."}
        if name == "youtube_captions":
            vid = video_id(args["url"])
            result = subprocess.run([sys.executable, str(ROOT / "youtube_reader.py"), vid],
                                    capture_output=True, text=True, encoding="utf-8", timeout=60)
            if result.returncode:
                return {"error": result.stdout[-1500:] or "Could not retrieve captions."}
            return {"url": "https://www.youtube.com/watch?v=" + vid, "captions": result.stdout[:24000],
                    "truncated": len(result.stdout) > 24000}
        if name == "save_note":
            self.store.note(self.key, args["title"], args["body"], args["source"])
            return {"saved": True}
        raise ValueError("Unknown tool.")

    def undo(self):
        edit = self.store.last_edit(self.key)
        if not edit:
            raise ValueError("No saved edit to undo.")
        p = self.path(edit["path"])
        if not p.exists() or p.read_bytes() != edit["after"]:
            raise ValueError("File changed since the assistant edited it. Undo was not applied.")
        if edit["before"] is None:
            p.unlink()
        else:
            p.write_bytes(edit["before"])
        self.store.mark_undone(edit["id"])
        return edit["path"]


