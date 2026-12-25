# Natural requests and conversation

Nova recognizes ordinary requests to create, edit, read, inspect, check, and
research. Describe the behavior in plain language. A filename is useful for
editing an existing file. Nova asks for it when it cannot identify one.

Examples

- Can you create a script so clicking another player ragdolls them?
- Make a cooldown module with 2 seconds.
- Fix Camera.luau to use a shorter tween.
- Inspect my project.
- What do you mean by that?

New files and edits still require approval. The click-ragdoll reference targets
R15 and belongs in ServerScriptService. Its runtime behavior needs Studio testing.
The module examples return tables and should be installed as ModuleScripts.

## Reading and practice

The Art of Conversation: Twelve Golden Rules, Josephine Turck Baker, is available
from Project Gutenberg at https://www.gutenberg.org/ebooks/63995. Gutenberg lists
it as public domain in the United States. It is a historical work, so its social
conventions are not all appropriate today.

Digital.gov's plain language guides are at
https://digital.gov/guides/plain-language. They emphasize writing for the
intended audience and checking whether readers understand.

Nova uses original examples of clarifying questions, corrections, disagreement,
uncertainty, and concise replies. These examples are available as context for a
configured local chat model and as JSONL for optional conversation training.
The fallback uses local rules. No neural chat model was trained by this update.

Run `python practice_communication.py --publish` to export the examples and a
fresh report. The test uses isolated conversations and forces the local fallback.
It checks simple response criteria and cannot establish general fluency.

Recent chats can be renamed using Edit in the sidebar. User messages have an
Edit control. Saving a message leaves subsequent replies unchanged.
