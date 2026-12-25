"""Import local or explicitly supplied reference text into Nova's lesson pools."""
import argparse
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from luau_check import check
from storage import data_dir


@dataclass
class CodeLesson:
    prompt: str
    code: str
    heading: str
    context: str
    url: str
    fetched_at: str
    license: str
    evidence_status: str = 'unverified'
    digest: str = ''
    quality_notes: list[str] = field(default_factory=list)


def content_digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def verify_luau_snippet(code):
    issues = check(code)
    analyzer = Path(__file__).resolve().parent / 'tools' / 'luau' / 'luau-analyze.exe'
    if not issues and analyzer.exists():
        from lint_training_data import analyze_snippet
        issues = analyze_snippet(code, analyzer)
    # The local checker is heuristic. Passing it does not establish runtime behavior.
    return not issues, 'unverified', [str(i) for i in issues]


def learn_from_text(raw_text, url, license_name='unknown', force=False, documented=False):
    root = data_dir()
    digests_path = root / 'web_digests.json'
    digests = json.loads(digests_path.read_text(encoding='utf-8')) if digests_path.exists() else {}
    digest = content_digest(raw_text)
    if not force and digests.get(url) == digest:
        return {'status': 'unchanged', 'saved_lessons': 0, 'saved_chunks': 0}
    now = datetime.now(timezone.utc).isoformat()
    sections = re.split(r'(?m)(?=^#{1,4}\s+)', raw_text)
    chunks, lessons = [], []
    for section in sections:
        section = section.strip()
        if not section:
            continue
        match = re.match(r'^#{1,4}\s+([^\n]+)', section)
        heading = match.group(1).strip() if match else 'Introduction'
        body = section[match.end():] if match else section
        fences = list(re.finditer(r'```(?:luau|lua)(?:[ \t][^\n]*)?\s*\n(.*?)```', body, re.I | re.S))
        prose = re.sub(r'```.*?```', '', body, flags=re.S).strip()
        if prose:
            chunks.append({'heading': heading, 'text': prose, 'url': url, 'license': license_name,
                           'fetched_at': now, 'digest': digest})
        for fence in fences:
            code = fence.group(1).strip()
            ok, status, notes = verify_luau_snippet(code)
            if ok:
                lessons.append(asdict(CodeLesson('Write a Luau example for ' + heading + '.', code,
                    heading, prose[:500], url, now, license_name,
                    'documented' if documented else status, digest, notes)))
    for name, rows in [('web_chunks.jsonl', chunks), ('web_lessons.jsonl', lessons)]:
        with (root / name).open('a', encoding='utf-8') as out:
            for row in rows:
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
    digests[url] = digest
    digests_path.write_text(json.dumps(digests, indent=2), encoding='utf-8')
    return {'status': 'learned', 'saved_lessons': len(lessons), 'saved_chunks': len(chunks)}


def load_web_pool(path=None):
    from learning_state import quarantined_urls
    blocked = quarantined_urls()
    path = Path(path) if path is not None else data_dir() / 'web_lessons.jsonl'
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        try:
            row = json.loads(line)
            if isinstance(row, dict) and row.get('url') not in blocked:
                rows.append(row)
        except ValueError:
            continue
    return rows


def close_learning_loop(lessons, generate_fn, limit=20):
    """Record static-check-passing practice as unverified; runtime tests are still needed."""
    root = data_dir()
    results = []
    for lesson in list(lessons)[:max(0, limit)]:
        code = generate_fn(lesson['prompt'])
        ok, _, notes = verify_luau_snippet(code)
        if ok:
            results.append(dict(lesson, code=code, evidence_status='unverified', quality_notes=notes))
    if results:
        with (root / 'practice_attempts.jsonl').open('a', encoding='utf-8') as out:
            for row in results:
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, help='Local Markdown reference file')
    parser.add_argument('--license', default='unknown')
    args = parser.parse_args()
    print(learn_from_text(args.file.read_text(encoding='utf-8-sig'), args.file.resolve().as_uri(), args.license))
