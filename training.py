"""Local corpus collection and resumable transformer training."""
import argparse
import json
from pathlib import Path
import random
import time
import numpy as np
from nova_model import Transformer, BOS, EOS

TEXT = {".txt", ".md", ".lua", ".luau", ".py", ".js", ".ts", ".json", ".html", ".css"}

def corpus_bytes(folder, limit=16_000_000, exclude_quarantined=False):
    root = Path(folder).resolve()
    if not root.is_dir():
        raise ValueError("Choose an existing corpus folder.")
    chunks, size = [], 0
    if exclude_quarantined:
        from training_quality import code_digest, quarantined_hashes
        blocked = quarantined_hashes()
    import os
    for base, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in
                         {"node_modules", "__pycache__", "data", ".venv"})
        for file in sorted(files):
            p = Path(base) / file
            if file.startswith(".") or p.is_symlink() or p.suffix.lower() not in TEXT:
                continue
            if p.stat().st_size > limit - size:
                continue
            try:
                text = p.read_text(encoding="utf-8-sig")
            except (UnicodeError, OSError):
                continue
            if exclude_quarantined and p.suffix.lower() in ('.lua', '.luau') and code_digest(text) in blocked:
                continue
            chunk = ("\n<file>\n" + text + "\n</file>\n").encode("utf-8")
            if size + len(chunk) <= limit:
                chunks.append(chunk)
                size += len(chunk)
            if size >= limit:
                break
    return b"".join(chunks)

def train(folder, checkpoint, steps=200, resume=False, stop_file=None, report=print, preset="small", batch_size=4,
          byte_limit=16_000_000):
    raw = corpus_bytes(folder, limit=byte_limit, exclude_quarantined=True)
    if len(raw) < 512:
        raise ValueError("Corpus needs at least 512 bytes of UTF-8 text or code.")
    checkpoint = Path(checkpoint)
    configs = {"small": dict(context=64, width=64, heads=4, layers=2),
               "medium": dict(context=128, width=96, heads=4, layers=3),
               "large": dict(context=256, width=128, heads=8, layers=4)}
    if preset not in configs:
        raise ValueError("Unknown model preset.")
    model = Transformer.load(checkpoint) if resume else Transformer(**configs[preset])
    context = model.config["context"]
    chunks = raw.split(b"\n<file>\n")
    tokens = []
    closer = b"\n</file>\n"
    for chunk in chunks:
        if chunk.endswith(closer):  # the wrapper tag is not part of the code; EOS marks the end
            chunk = chunk[:-len(closer)] + b"\n"
        if chunk:
            tokens.extend((np.array([BOS], dtype=np.int64),
                           np.frombuffer(chunk, dtype=np.uint8).astype(np.int64),
                           np.array([EOS], dtype=np.int64)))
    ids = np.concatenate(tokens)
    split = int(len(ids) * .9)
    train_ids, valid_ids = ids[:split], ids[split:]
    held_out = len(valid_ids) >= context + 2
    if not held_out:
        train_ids, valid_ids = ids, ids[-(context + 2):]
    rng = np.random.default_rng(123 + model.step)
    def batch(data, n):
        starts = rng.integers(0, len(data) - context - 1, size=n)
        seq = data[starts[:, None] + np.arange(context + 2)]
        return seq[:, :-2], seq[:, 1:-1], seq[:, 2:]
    def validation():
        x, y, _ = batch(valid_ids, 4)
        logits = model.forward(x)
        logits = logits - logits.max(axis=-1, keepdims=True)
        loss = np.log(np.exp(logits).sum(axis=-1)) - np.take_along_axis(logits, y[..., None], -1)[..., 0]
        return float(loss.mean())
    report({"phase": "starting", "bytes": len(raw), "step": model.step,
            "validation_held_out": held_out})
    started = time.monotonic()
    for i in range(steps):
        if stop_file and Path(stop_file).exists():
            break
        x, y, future = batch(train_ids, batch_size)
        passes = 1 + i % model.config["max_passes"]
        loss = model.train_batch(x, y, future=future, passes=passes)
        if (i + 1) % 25 == 0 or i == 0 or i + 1 == steps:
            model.save(checkpoint)
            report({"phase": "training", "step": model.step, "loss": round(loss, 4),
                    "validation": round(validation(), 4), "seconds": round(time.monotonic() - started, 1)})
    model.save(checkpoint)
    report({"phase": "finished", "step": model.step})

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("checkpoint")
    parser.add_argument("steps", type=int)
    parser.add_argument("resume", choices=["yes", "no"])
    parser.add_argument("stop_file")
    parser.add_argument("--preset", choices=["small", "medium", "large"], default="small")
    parser.add_argument("--batch", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.steps <= 5000:
        raise SystemExit("Steps must be between 1 and 5000.")
    try:
        train(args.folder, args.checkpoint, args.steps, args.resume == "yes", args.stop_file,
              lambda x: print(json.dumps(x), flush=True), args.preset, max(1, min(32, args.batch)))
    except Exception as exc:
        print(json.dumps({"phase": "error", "error": str(exc)}), flush=True)
        raise SystemExit(1)
