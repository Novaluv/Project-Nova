"""Version and select locally trained checkpoints using measured results."""
import json
import shutil
import time
from pathlib import Path
from transcoder import model_hash
from storage import data_dir

class Models:
    def snapshot_adapter(self, data_folder):
        """Retain the previous local adapter and its configuration as one archive."""
        from zipfile import ZipFile, ZIP_DEFLATED
        root = Path(data_folder)
        adapter = root / 'llm_adapter'
        config = root / 'llm.json'
        if not adapter.is_dir() or not config.is_file():
            return ''
        import tempfile
        import hashlib
        fd, name = tempfile.mkstemp(dir=self.folder, suffix='.tmp')
        import os
        os.close(fd)
        temp = Path(name)
        try:
            with ZipFile(temp, 'w', ZIP_DEFLATED) as archive:
                archive.write(config, 'llm.json')
                for item in sorted(adapter.rglob('*')):
                    if item.is_file():
                        archive.write(item, item.relative_to(root).as_posix())
            digest = hashlib.sha256(temp.read_bytes()).hexdigest()
            destination = self.folder / ('adapter_' + digest + '.zip')
            os.replace(temp, destination)
            return digest
        finally:
            temp.unlink(missing_ok=True)

    def __init__(self, folder=None):
        self.folder = Path(folder) if folder else data_dir() / "models"
        self.folder.mkdir(parents=True, exist_ok=True)
    def snapshot(self, checkpoint):
        checkpoint = Path(checkpoint)
        if not checkpoint.exists():
            return ""
        sha = model_hash(checkpoint)
        dest = self.folder / (sha + ".npz")
        if not dest.exists():
            shutil.copy2(checkpoint, dest)
        return sha
    def list(self):
        return [{"id": p.stem, "bytes": p.stat().st_size, "created": p.stat().st_mtime}
                for p in sorted(self.folder.glob("*.npz"), key=lambda p: p.stat().st_mtime, reverse=True)]
    def path(self, sha):
        if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("Invalid local model ID.")
        path = self.folder / (sha + ".npz")
        if not path.exists():
            raise ValueError("Local model not found.")
        return path
    def activate(self, sha, checkpoint):
        src, dst = self.path(sha), Path(checkpoint)
        tmp = dst.with_suffix(".copy")
        shutil.copy2(src, tmp)
        tmp.replace(dst)

    def route(self, evaluations, effort, fallback):
        """Compare only runs on the same evaluation corpus; prefer current if evidence is sparse."""
        rows = []
        for row in evaluations:
            try:
                result = json.loads(row["result"])
                sha = result["checkpoint_sha256"]
                self.path(sha)
                rows.append((result["corpus_sha256"], sha, float(result["passes"]["3"]["cross_entropy"]),
                             int(result["model_parameters"])))
            except (KeyError, ValueError, TypeError):
                continue
        if len({r[0] for r in rows}) != 1 or len({r[1] for r in rows}) < 2:
            return Path(fallback)
        best = min(r[2] for r in rows)
        if effort == "fast":
            candidates = [r for r in rows if r[2] <= best + .1]
            winner = min(candidates, key=lambda r: r[3])
        else:
            winner = min(rows, key=lambda r: r[2])
        return self.path(winner[1])
