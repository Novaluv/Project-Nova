"""Import selected places and optionally train Nova's local model on their scripts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time

from learn_game import game_sources, measure
from curriculum import SECRET
from storage import data_dir


def import_games(paths, destination):
    if destination.exists():
        raise ValueError("Dataset already exists. Choose a new --dataset directory.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    records, counts, skipped = {}, {}, 0
    for path in paths:
        count = 0
        for label, code in game_sources(path):
            if not code.strip() or SECRET.search(code):
                skipped += 1
                continue
            count += 1
            key = hashlib.sha256(code.encode("utf-8")).hexdigest()
            if key not in records:
                records[key] = {"code": code, "sources": []}
            records[key]["sources"].append({"game": Path(path).name, "script": label})
        counts[Path(path).name] = count
    if not records:
        raise ValueError("No usable script sources found.")
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        root = Path(temporary) / "dataset"
        (root / "train").mkdir(parents=True)
        (root / "heldout").mkdir()
        with (root / "manifest.jsonl").open("w", encoding="utf-8") as manifest:
            for key, row in sorted(records.items()):
                split = "heldout" if int(key[:8], 16) % 10 == 0 else "train"
                (root / split / (key + ".luau")).write_text(row["code"], encoding="utf-8")
                manifest.write(json.dumps({"hash": key, "split": split, "sources": row["sources"]}) + "\n")
        os.replace(root, destination)
    return {"per_game": counts, "unique_scripts": len(records), "skipped": skipped}


def train_dataset(dataset, steps):
    from nova_model import Transformer
    from training import train
    if not 1 <= steps <= 5000 or not (dataset / "train").is_dir():
        raise ValueError("Choose a valid dataset and 1–5000 steps.")
    held = [(p.stem, p.name, p.read_text(encoding="utf-8"))
            for p in sorted((dataset / "heldout").glob("*.luau"))]
    root = data_dir()
    checkpoint = root / "nova.npz"
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        candidate = Path(temporary) / "candidate.npz"
        before = None
        if checkpoint.exists():
            candidate.write_bytes(checkpoint.read_bytes())
            before = measure(Transformer.load(candidate), held)
        train(dataset / "train", candidate, steps=steps, resume=candidate.exists(),
              report=lambda event: print(json.dumps(event), flush=True),
              preset="large", batch_size=2, byte_limit=128_000_000)
        after = measure(Transformer.load(candidate), held)
        os.replace(candidate, checkpoint)
    result = {"time": time.time(), "source": str(dataset), "steps": steps,
              "held_out_scripts": len(held), "held_out_loss_before": before, "held_out_loss_after": after}
    with (root / "training_runs.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(result) + "\n")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, action="append", default=[])
    p.add_argument("--dataset", type=Path, default=data_dir() / "game_lessons")
    p.add_argument("--train", action="store_true")
    p.add_argument("--steps", type=int, default=200)
    args = p.parse_args()
    if args.game:
        print(json.dumps(import_games(args.game, args.dataset)), flush=True)
    elif not args.train:
        p.error("Choose --game to import or --train to train an existing dataset.")
    if args.train:
        print(json.dumps(train_dataset(args.dataset, args.steps)), flush=True)
