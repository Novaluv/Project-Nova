"""Balance original prompt practice with previously learned game-code rehearsal."""
import argparse
import json
from pathlib import Path
import random
import tempfile
import time
import os

from original_prompts import examples
from storage import data_dir
from learn_game import measure
from nova_model import Transformer
from training import train


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=300)
    parser.add_argument("--repeats", type=int, default=20)
    args = parser.parse_args()
    if not 1 <= args.steps <= 5000 or not 1 <= args.repeats <= 100:
        parser.error("Use 1–5000 steps and 1–100 repeats.")
    root = data_dir()
    rows = list(examples())
    original_hold = [(r["id"], r["id"], r["code"]) for r in rows if r["split"] == "heldout"]
    game_hold = [(p.stem, p.name, p.read_text(encoding="utf-8"))
                 for p in sorted((root / "game_lessons" / "heldout").glob("*.luau"))]
    game_train = sorted((root / "game_lessons" / "train").glob("*.luau"))
    if not game_hold or not game_train:
        parser.error("Game lessons are required for rehearsal.")
    random.Random(42).shuffle(game_train)
    checkpoint = root / "nova.npz"
    model = Transformer.load(checkpoint)
    before = {"original": measure(model, original_hold), "game": measure(model, game_hold)}
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        work = Path(temporary)
        corpus = work / "corpus"
        corpus.mkdir()
        for p in game_train[:1000]:
            (corpus / ("g_" + p.name)).write_bytes(p.read_bytes())
        for row in rows:
            if row["split"] == "train":
                for repeat in range(args.repeats):
                    (corpus / f"p_{row['id']}_{repeat}.luau").write_text(
                        "-- " + row["prompt"] + "\n" + row["code"], encoding="utf-8")
        candidate = work / "candidate.npz"
        candidate.write_bytes(checkpoint.read_bytes())
        train(corpus, candidate, steps=args.steps, resume=True, preset="large", batch_size=2,
              report=lambda event: print(json.dumps(event), flush=True))
        model = Transformer.load(candidate)
        after = {"original": measure(model, original_hold), "game": measure(model, game_hold)}
        # Compare against the checkpoint before the original-only training run.
        # Rehearsal may trade some new-set loss for recovery on older code.
        log = root / "training_runs.jsonl"
        history = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()
                   if line.strip()] if log.exists() else []
        previous = next((r for r in reversed(history) if r.get("source") == "original_prompt_lessons"), None)
        baseline = ({"original": previous["original_loss_before"], "game": previous["game_loss_before"]}
                    if previous else before)
        installed = (all(baseline[k] is not None and after[k] is not None
                         and after[k] < baseline[k] for k in before)
                     and after["game"] < before["game"])
        if installed:
            os.replace(candidate, checkpoint)
    result = {"time": time.time(), "source": "original_lessons_with_game_rehearsal",
              "steps": args.steps, "before": before, "after": after,
              "baseline": baseline, "installed": installed}
    with (root / "training_runs.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(result) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
