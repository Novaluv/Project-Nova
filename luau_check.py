"""Heuristic Luau verifier used to filter Nova's own output.

Checks block/bracket balance (function/if/do/repeat ... end/until), degenerate output,
and can recover the longest *complete* prefix of a truncated generation.
Set NOVA_LUAU_ANALYZE=1 to also run `luau-analyze` (if installed) and reject syntax errors.
"""
import os
import re
import shutil
import subprocess
import tempfile

STRIP = re.compile(
    r"--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[.*?\]\2\]"
    r"|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`", re.S)
TOKEN = re.compile(r"[A-Za-z_]\w*|\.\.|==|~=|<=|>=|[=(){}\[\],+\-*/<>]")
PAIR = {")": "(", "}": "{", "]": "["}
# An `if` after one of these starts an if-expression (no matching `end`).
EXPR_PREV = {"=", "(", ",", "{", "==", "~=", "<", ">", "<=", ">=", "+", "-", "*", "/",
             "..", "return", "and", "or", "not"}
DANGLING = re.compile(r"(=|,|\(|\{|\.\.|\+|-|\*|/|\band|\bor|\bnot)\s*$")


def _blank(match):
    return "\n" * match.group(0).count("\n") or " "


def analyze(code):
    """Return (issues, per_line, clean_lines); issues are (line, message)."""
    clean = STRIP.sub(_blank, code).split("\n")
    stack, brackets, issues, per_line, prev = [], [], [], [], None
    for number, line in enumerate(clean, 1):
        for tok in TOKEN.findall(line):
            if tok in ("(", "{", "["):
                brackets.append(tok)
            elif tok in PAIR:
                if brackets and brackets[-1] == PAIR[tok]:
                    brackets.pop()
                else:
                    issues.append((number, "unmatched " + tok))
            elif tok in ("function", "do"):
                stack.append("end")
            elif tok == "if":
                if prev not in EXPR_PREV:
                    stack.append("end")
            elif tok == "repeat":
                stack.append("until")
            elif tok in ("end", "until"):
                if stack and stack[-1] == tok:
                    stack.pop()
                else:
                    issues.append((number, "unexpected " + tok))
            prev = tok
        per_line.append((len(stack), len(brackets)))
    if stack:
        issues.append((len(clean), "unclosed block"))
    if brackets:
        issues.append((len(clean), "unclosed bracket"))
    return issues, per_line, clean


def quality_issues(code):
    lines = code.split("\n")
    body = [l for l in lines if l.strip() and not l.strip().startswith("--")]
    issues = []
    if len(body) < 3:
        issues.append("too short")
    if "<file>" in code or "</file>" in code or "\ufffd" in code:
        issues.append("corrupt text")
    run = 1
    for a, b in zip(lines, lines[1:]):
        run = run + 1 if a.strip() and a == b else 1
        if run >= 5:
            issues.append("repeated line loop")
            break
    if any(len(l) > 300 for l in lines):
        issues.append("overlong line")
    return issues


def _analyzer(code):
    exe = shutil.which("luau-analyze")
    if os.environ.get("NOVA_LUAU_ANALYZE") != "1" or not exe:
        return []
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "x.luau")
        with open(path, "w", encoding="utf-8") as f:
            f.write(code)
        out = subprocess.run([exe, path], capture_output=True, text=True, timeout=20)
    return [l for l in (out.stdout + out.stderr).splitlines() if "SyntaxError" in l][:3]


def check(code):
    """List of problems; empty means the code passed every check."""
    issues = ["line %d: %s" % i for i in analyze(code)[0]]
    return issues + quality_issues(code) + _analyzer(code)


def complete_prefix(code):
    """Longest prefix that is balanced and ends on a finished line ('' if none)."""
    issues, per_line, clean = analyze(code)
    lines = code.split("\n")
    limit = len(lines) if not issues else issues[0][0] - 1
    best = 0
    for i in range(min(limit, len(per_line))):
        depth, brackets = per_line[i]
        if depth == 0 and brackets == 0 and lines[i].strip() and not DANGLING.search(clean[i]):
            best = i + 1
    return "\n".join(lines[:best]).rstrip() + "\n" if best else ""
