"""Generate advanced Luau creation lessons and practice on the local model."""
import argparse
import json
import random
import tempfile
from pathlib import Path

from advanced_templates import TEMPLATES
from storage import data_dir
from teach_games import train_dataset


def make_examples():
    for name, (prompt, code) in TEMPLATES.items():
        yield {"name": name, "prompt": prompt + " Return a reusable Luau ModuleScript.",
               "code": code.strip() + "\n"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.steps <= 5000:
        parser.error("Use 1–5000 steps.")
    root = data_dir()
    games = root / "game_lessons"
    if not (games / "heldout").is_dir():
        parser.error("Import game lessons first.")
    examples = list(make_examples())
    output = root / "advanced_creation_lessons.jsonl"
    temporary_output = output.with_suffix(".tmp")
    with temporary_output.open("w", encoding="utf-8") as stream:
        for row in examples:
            messages = [{"role": "user", "content": row["prompt"]},
                        {"role": "assistant", "content": row["code"]}]
            stream.write(json.dumps({"messages": messages}) + "\n")
    temporary_output.replace(output)
    print(json.dumps({"creation_lessons": len(examples), "path": str(output)}), flush=True)
    if args.prepare_only:
        return
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        corpus = Path(temporary)
        (corpus / "train").mkdir()
        (corpus / "heldout").mkdir()
        for path in (games / "heldout").glob("*.luau"):
            (corpus / "heldout" / path.name).write_bytes(path.read_bytes())
        # Retain real project code alongside the new modules.
        paths = sorted((games / "train").glob("*.luau"))
        random.Random(42).shuffle(paths)
        for index, path in enumerate(paths[:1000]):
            (corpus / "train" / f"{index:05d}_game.luau").write_bytes(path.read_bytes())
        # Repeat the small curated set so it is sampled alongside the game corpus.
        for repeat in range(12):
            for index, row in enumerate(examples):
                number = repeat * len(examples) + index
                (corpus / "train" / f"a{number:05d}_{row['name']}.luau").write_text(
                    "-- " + row["prompt"] + "\n" + row["code"], encoding="utf-8")
        print(json.dumps(train_dataset(corpus, args.steps)), flush=True)


if __name__ == "__main__":
    main()
