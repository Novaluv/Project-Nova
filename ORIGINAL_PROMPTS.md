# Original Roblox scripting lessons

The generator creates 162 prompt and reference-solution pairs across 27
families. They are written independently of the imported game scripts. Each
family has five training variations and one held-out variation. The held-out
variations share their family with training, so they do not measure performance
on entirely new tasks.

From the Nova folder, use the commands below in PowerShell.

    .\.venv\Scripts\python.exe practice_original.py
    .\.venv\Scripts\python.exe practice_original.py --train --steps 200
    .\.venv\Scripts\python.exe backup_nova.py

The first command exports an index and JSONL files into Nova's data folder.
The second trains the local byte model on training examples. It retains the
candidate only if held-out original-lesson loss improves. The training log
also reports a sampled comparison on held-out game code. The optional chat
JSONL contains training examples only and can be supplied to the existing
LoRA training workflow if its dependencies and a base model are installed.

The built-in Luau check checks block and bracket balance heuristically.
Reference solutions still need runtime verification in Roblox Studio.

Original-only training can reduce performance on older code. To rehearse a
sample of existing game code alongside the new training prompts, run

    .\.venv\Scripts\python.exe rehearse_original.py --steps 300 --repeats 20
    .\.venv\Scripts\python.exe backup_nova.py

Rehearsal compares both samples to the pre-original-training baseline before
installing a candidate. The game code is used for retention, and the new
prompts remain independently generated.
