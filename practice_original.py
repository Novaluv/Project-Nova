"""Generate original Luau lessons and optionally train Nova's local byte model."""
import argparse
import json
import os
from pathlib import Path
import tempfile
import time

from original_prompts import examples
from storage import data_dir


def export(root, rows):
    destination = root / "original_prompt_lessons.jsonl"
    temporary = destination.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    temporary.replace(destination)
    chat = root / "original_prompt_chat.jsonl"
    temporary = chat.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        for row in rows:
            if row["split"] == "train":
                messages = [{"role": "user", "content": row["prompt"]},
                            {"role": "assistant", "content": row["code"]}]
                stream.write(json.dumps({"messages": messages}, ensure_ascii=False) + "\n")
    temporary.replace(chat)
    index = root / "original_prompt_index.md"
    lines = ["# Original Roblox scripting prompts", "",
             "Each prompt has a reference solution in original_prompt_lessons.jsonl.", ""]
    for number, row in enumerate(rows, 1):
        lines.append(f"{number}. **{row['id']}** ({row['split']}) — {row['prompt']}")
    temporary = index.with_suffix(".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    temporary.replace(index)


def fit(root, rows, steps):
    from nova_model import Transformer
    from training import train
    from learn_game import measure
    checkpoint = root / "nova.npz"
    held = [(r["id"], r["id"], r["code"]) for r in rows if r["split"] == "heldout"]
    games = [(p.stem, p.name, p.read_text(encoding="utf-8"))
             for p in sorted((root / "game_lessons" / "heldout").glob("*.luau"))]
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        work = Path(temporary)
        corpus = work / "corpus"
        corpus.mkdir()
        for row in rows:
            if row["split"] != "train":
                continue
            # Oversample the small exercise set during byte-model training.
            for repeat in range(5):
                (corpus / f"{row['id']}_{repeat}.luau").write_text(
                    "-- " + row["prompt"] + "\n" + row["code"], encoding="utf-8")
        candidate = work / "candidate.npz"
        before = Transformer.load(checkpoint)
        before_new = measure(before, held)
        before_games = measure(before, games) if games else None
        candidate.write_bytes(checkpoint.read_bytes())
        train(corpus, candidate, steps=steps, resume=True, preset="large", batch_size=2,
              report=lambda event: print(json.dumps(event), flush=True))
        after = Transformer.load(candidate)
        after_new = measure(after, held)
        after_games = measure(after, games) if games else None
        result = {"time": time.time(), "source": "original_prompt_lessons", "steps": steps,
                  "original_loss_before": before_new, "original_loss_after": after_new,
                  "game_loss_before": before_games, "game_loss_after": after_games}
        # Keep the original checkpoint if the new exercises did not improve.
        result["installed"] = after_new is not None and before_new is not None and after_new < before_new
        if result["installed"]:
            os.replace(candidate, checkpoint)
        with (root / "training_runs.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(result) + "\n")
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", action="store_true")
    parser.add_argument("--steps", type=int, default=200)
    args = parser.parse_args()
    if not 1 <= args.steps <= 5000:
        parser.error("Use 1–5000 steps.")
    rows = list(examples())
    if len({r["prompt"] for r in rows}) != len(rows):
        raise ValueError("Duplicate prompts")
    root = data_dir()
    export(root, rows)
    print(json.dumps({"total": len(rows), "training": sum(r["split"] == "train" for r in rows),
                      "heldout": sum(r["split"] == "heldout" for r in rows)}), flush=True)
    if args.train:
        print(json.dumps(fit(root, rows, args.steps)), flush=True)


if __name__ == "__main__":
    main()
