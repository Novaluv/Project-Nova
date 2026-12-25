# Bounded learning

Preview with `python auto_learn.py --dry-run --train`.
Run a reading-only cycle with `python auto_learn.py --max-pages 3 --max-practice 2`.
Add `--train` for one two-step byte-model candidate. The candidate is evaluated against the existing checkpoint before promotion. A zero-pass evaluation or a regression rejects it. The previous checkpoint remains active. The suite checks static properties and token presence, so it cannot establish Roblox runtime correctness.

The source manifest contains eight Roblox Creator Docs pages. Documentation is attributed under CC BY 4.0 and code under the repository's separate code license. Source URLs, timestamps, licenses, digests and evidence status are retained. See [documentation license](https://github.com/Roblox/creator-docs/blob/main/LICENSE) and [code license](https://github.com/Roblox/creator-docs/blob/main/LICENSE-CODE). Review individual source notices before adding new sources.

Practice output remains unverified until an independent runtime test exists. The runner does not execute fetched Luau. BM25 retrieval can use cached chunks even when no candidate is promoted. Rollbacks quarantine the sampled source URLs for training and queue weak topics. Three consecutive automated rollbacks pause the runner. Review `data/learning_quarantine.json` and `data/auto_learn_state.json` before manually clearing the pause. Quarantined sources remain available as attributed reference text and are excluded from training and further fetching.

On Windows, run `powershell -File schedule_learning.ps1` to schedule a daily 03:00 cycle. Use `-Remove` to remove the task. The scheduled cycle has a 15-minute process timeout and uses at most two practice prompts. Keep Nova idle during training.
