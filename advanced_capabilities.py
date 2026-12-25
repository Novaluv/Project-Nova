"""Export a small local curriculum for review."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import hashlib
from pathlib import Path
from storage import data_dir


@dataclass
class AdvancedLesson:
    capability: str
    topic: str
    prompt: str
    target: str
    license: str = 'local-authored'
    evidence_status: str = 'unverified'


ADVANCED_CURRICULUM = [
    AdvancedLesson('luau_patterns', 'state_machine', 'Write a Luau module with guarded state transitions.', '''--!strict
type State = "Idle" | "Active"
local Machine = {}
function Machine.new()
    local state: State = "Idle"
    return {
        getState = function(): State return state end,
        toggle = function()
            if state == "Idle" then
                state = "Active"
            else
                state = "Idle"
            end
        end,
    }
end
return Machine'''),
    AdvancedLesson('communication', 'clarifying_ui', 'A developer asks for a better UI. How should you respond?',
                   'Which screen should I improve, and what feels difficult to use? I can start with layout and readability once I know the target device.'),
]


def export_advanced_pool(path=None):
    path = Path(path) if path else data_dir() / 'advanced_lessons.jsonl'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8') as out:
        for lesson in ADVANCED_CURRICULUM:
            row = asdict(lesson)
            row.update(url='local://advanced_capabilities/' + lesson.topic,
                       fetched_at=datetime.now(timezone.utc).isoformat(),
                       digest=hashlib.sha256(lesson.target.encode('utf-8')).hexdigest())
            if lesson.capability == 'luau_patterns':
                row['code'] = lesson.target
            out.write(json.dumps(row, ensure_ascii=False) + '\n')
    return len(ADVANCED_CURRICULUM)


if __name__ == '__main__':
    print('Exported', export_advanced_pool(), 'advanced lessons.')
