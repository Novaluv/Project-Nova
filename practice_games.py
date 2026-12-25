"""Create editing lessons from imported games and practice on local copies."""
import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path

from storage import data_dir
from teach_games import train_dataset

# Skip comments and strings when looking for editable numeric arguments.
TOKEN = re.compile(
    r'--\[(?P<eq>=*)\[[\s\S]*?\](?P=eq)\]|'
    r'\[(?P<long>=*)\[[\s\S]*?\](?P=long)\]|'
    r'--[^\n]*|"(?:\\.|[^"\\])*"|\x27(?:\\.|[^\x27\\])*\x27|'
    r'[A-Za-z_][A-Za-z_0-9]*|(?:\d+\.\d+|\d+)|[^\s]',
)
NUMBER = re.compile(r'\d+(?:\.\d+)?\Z')


def edit(code, variation=0):
    """Change one explicit timing argument, or document an unchanged script."""
    tokens = list(TOKEN.finditer(code))
    choices = []
    for i in range(len(tokens) - 5):
        values = [m.group() for m in tokens[i:i + 5]]
        if (values[:4] in (["task", ".", "wait", "("], ["TweenInfo", ".", "new", "("])
                and NUMBER.fullmatch(values[4]) and tokens[i + 5].group() in (",", ")")
                and (i == 0 or tokens[i - 1].group() not in (".", ":"))):
            choices.append((values[0], tokens[i + 4]))
    if choices:
        selected = variation % len(choices)
        kind, number = choices[selected]
        old = float(number.group())
        if 0 <= old <= 60:
            new = round(old + (0.25, 0.5, 1.0)[variation % 3], 3)
            prompt = f"Increase duration in matching timing call #{selected + 1} ({kind}) from {number.group()} to {new:g} seconds."
            return prompt, code[:number.start()] + f"{new:g}" + code[number.end():], "timing"
    # Preserve Luau directives at the start of the file.
    lines = code.splitlines(keepends=True)
    index = 0
    while index < len(lines) and lines[index].startswith("--!"):
        index += 1
    lines.insert(index, "-- Practice copy of an imported Roblox script.\n")
    return "Add a comment identifying this as a practice copy. Preserve its behavior.", "".join(lines), "documentation"


def make_lessons(dataset, output, variation):
    """Write prompt/answer pairs and a temporary corpus with the original split."""
    corpus = output / "corpus"
    for split in ("train", "heldout"):
        (corpus / split).mkdir(parents=True)
    counts = {"timing": 0, "documentation": 0}
    with (output / "lessons.jsonl").open("w", encoding="utf-8") as stream:
        for split in ("train", "heldout"):
            for path in sorted((dataset / split).glob("*.luau")):
                code = path.read_text(encoding="utf-8")
                prompt, edited, kind = edit(code, variation)
                counts[kind] += 1
                if split == "train":
                    stream.write(json.dumps({"source": path.stem, "kind": kind,
                                             "prompt": prompt, "input": code, "output": edited},
                                            ensure_ascii=False) + "\n")
                    (corpus / split / path.name).write_text("-- " + prompt + "\n" + edited, encoding="utf-8")
                else:
                    # Evaluate against untouched, held-out source scripts.
                    (corpus / split / path.name).write_text(code, encoding="utf-8")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=1)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.rounds <= 10 or not 1 <= args.steps <= 5000:
        parser.error("Use 1–10 rounds and 1–5000 steps per round.")
    root = data_dir()
    dataset = root / "game_lessons"
    if not (dataset / "train").is_dir() or not (dataset / "heldout").is_dir():
        parser.error("Import game lessons with teach_games.py first.")
    for round_number in range(args.rounds):
        with tempfile.TemporaryDirectory(dir=root) as temporary:
            work = Path(temporary)
            counts = make_lessons(dataset, work, round_number)
            # Publish the latest training pairs only after creation succeeds.
            lessons = root / "game_edit_lessons.jsonl"
            staged = root / "game_edit_lessons.jsonl.tmp"
            shutil.copyfile(work / "lessons.jsonl", staged)
            staged.replace(lessons)
            print(json.dumps({"round": round_number + 1, "edits": counts}), flush=True)
            if not args.prepare_only:
                print(json.dumps(train_dataset(work / "corpus", args.steps)), flush=True)


if __name__ == "__main__":
    main()
