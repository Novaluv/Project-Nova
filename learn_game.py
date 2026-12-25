"""Inspect or train Nova's local byte model on a selected Roblox game."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time

from curriculum import SECRET, iter_sources, rbx_scripts
from storage import data_dir


def game_sources(path):
    path = Path(path).resolve()
    if path.is_dir():
        yield from iter_sources(path)
    elif path.suffix.lower() in (".rbxlx", ".rbxmx"):
        for label, code in rbx_scripts(path):
            if len(code) <= 200000 and not SECRET.search(code):
                yield label, code
    elif path.suffix.lower() in (".lua", ".luau"):
        yield path.name, path.read_text(encoding="utf-8-sig")
    elif path.suffix.lower() in (".rbxl", ".rbxm"):
        from binary_places import binary_scripts
        yield from binary_scripts(path)
    else:
        raise ValueError("Choose a folder, Luau file, or Roblox XML place or model.")


def collect(path):
    seen, rows = set(), []
    for label, code in game_sources(path):
        code = code.strip()
        if len(code) < 40 or len(code) > 200000 or SECRET.search(code):
            continue
        key = hashlib.sha256(code.encode("utf-8")).hexdigest()
        if key not in seen:
            seen.add(key)
            rows.append((key, label, code))
    return sorted(rows)


def measure(model, scripts):
    import numpy as np
    context = model.config["context"]
    rng = np.random.default_rng(42)
    losses = []
    for _, _, code in scripts[:100]:
        ids = np.frombuffer(code.encode("utf-8"), dtype=np.uint8).astype(np.int64)
        if len(ids) < context + 1:
            continue
        start = int(rng.integers(0, len(ids) - context))
        seq = ids[start:start + context + 1]
        logits = model.forward(seq[None, :-1])
        logits = logits - logits.max(axis=-1, keepdims=True)
        loss = np.log(np.exp(logits).sum(axis=-1)) - np.take_along_axis(
            logits, seq[None, 1:, None], axis=-1)[..., 0]
        losses.append(float(loss.mean()))
    return round(float(np.mean(losses)), 5) if losses else None


def run(path, steps=200, train=False):
    rows = collect(path)
    # Split by content so duplicate scripts cannot enter both sets.
    held = [r for r in rows if int(r[0][:8], 16) % 5 == 0]
    training = [r for r in rows if int(r[0][:8], 16) % 5 != 0]
    report = dict(scripts=len(rows), training=len(training), held_out=len(held),
                  bytes=sum(len(r[2].encode("utf-8")) for r in rows))
    print(json.dumps(report), flush=True)
    if not train:
        return
    if not training or not 1 <= steps <= 5000:
        raise ValueError("Training needs usable scripts and 1–5000 steps.")
    from nova_model import Transformer
    from training import train as fit
    root = data_dir()
    checkpoint = root / "nova.npz"
    # Temporary training output leaves the active checkpoint intact until success.
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        temp = Path(tmp)
        corpus = temp / "corpus"
        corpus.mkdir()
        for i, (_, _, code) in enumerate(training):
            (corpus / f"script_{i:06d}.luau").write_text(code, encoding="utf-8")
        candidate = temp / "candidate.npz"
        before = None
        if checkpoint.exists():
            candidate.write_bytes(checkpoint.read_bytes())
            before = measure(Transformer.load(candidate), held)
        fit(corpus, candidate, steps=steps, resume=candidate.exists(),
            report=lambda event: print(json.dumps(event), flush=True), preset="large", batch_size=2)
        after = measure(Transformer.load(candidate), held)
        os.replace(candidate, checkpoint)
    report.update(time=time.time(), steps=steps, source=Path(path).name,
                  held_out_loss_before=before, held_out_loss_after=after)
    with (root / "training_runs.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(report) + "\n")
    print(json.dumps(report), flush=True)
    print("Training complete. Run backup_nova.py and refit the feature transcoder if needed.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", required=True, type=Path)
    p.add_argument("--steps", type=int, default=200)
    p.add_argument("--train", action="store_true", help="Update the active local model after training")
    a = p.parse_args()
    run(a.game, a.steps, a.train)
