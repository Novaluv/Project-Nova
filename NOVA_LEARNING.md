# Conversation and game learning

Nova uses the current chat thread and relevant saved notes for conversations.
Without a local chat model, it answers common Roblox concepts from its local
explanations and can show examples. This fallback has a limited vocabulary.
Use `/chat question` to explicitly start a conversation. Follow-ups such as
`show me an example` refer to the last recognized topic in the thread.

For fluent generation, configure a compatible Transformers instruction model
already stored on your PC, with PyTorch and Transformers installed in Nova's
Python environment:

    .\.venv\Scripts\python.exe chat_model.py --model "C:\path\to\local\model"
    .\.venv\Scripts\python.exe chat_model.py --disable

The optional standalone model is loaded from local files. An existing Nova
LoRA adapter can also be used for chat. Nova's small byte model is intended for
code experiments and is not a fluent chat model.

## Learn from game scripts

Install the optional binary-place decompressor once:

    .\.venv\Scripts\python.exe -m pip install -r requirements-places.txt

Import selected binary or XML places, Lua files, or folders:

    .\.venv\Scripts\python.exe teach_games.py --game "C:\path\game.rbxl" --dataset "data\my_game_lessons"

Add `--train --steps 200` to train the local byte model after importing.
Repeat `--game` for multiple places. To train an existing dataset:

    .\.venv\Scripts\python.exe teach_games.py --dataset "data\my_game_lessons" --train --steps 200

The importer deduplicates scripts, records their source names and separates a
held-out set by content hash. It skips empty scripts and entries matched by
Nova's existing sensitive-text filter. Training samples the training set;
one run does not necessarily visit every byte. Held-out loss measures
next-byte prediction and does not establish that generated scripts work.
After training, the previous feature transcoder no longer matches the model.
Refit it in Model lab if needed. Run `backup_nova.py` after a training run.

For optional LoRA conversation training, `chat_lessons.jsonl` contains sample
multi-turn examples. Pass `--chat-data chat_lessons.jsonl` to `finetune.py`
to mix them into a LoRA run. This requires the separately installed training
dependencies and a base model. The examples do not train Nova automatically.
