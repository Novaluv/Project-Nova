"""Small persistent state for bounded learning cycles."""
import json
from pathlib import Path
from storage import data_dir


def read_state(name, default):
    path = data_dir() / name
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def write_state(name, value):
    path = data_dir() / name
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2), encoding='utf-8')
    tmp.replace(path)


def quarantined_urls():
    return set(read_state('learning_quarantine.json', []))


def quarantine(urls):
    write_state('learning_quarantine.json', sorted(quarantined_urls() | set(urls)))
