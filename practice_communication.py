"""Export original dialogue examples and test Nova's local reply path."""
import argparse
import json
from pathlib import Path
import re
import tempfile
import time
from unittest.mock import patch

from agent import Project
from intelligence import NovaCore
from prompt_lessons import LESSONS
from storage import Store, data_dir

CASES = [
    ("I'm feeling frustrated with this result.", r"frustrat|expect|trouble"),
    ("I'm overwhelmed by the project.", r"frustrat|step|trouble"),
    ("Actually, I meant the server side.", r"correct|latest description"),
    ("I meant the animation, not the camera.", r"correct|latest description"),
    ("Are you sure about your answer?", r"check|verify"),
    ("Can you verify the result?", r"check|verify"),
    ("I disagree with that explanation.", r"assumption|evidence|disagree"),
    ("I don't agree with your conclusion.", r"assumption|evidence|disagree"),
    ("That did not work on my end.", r"error|output|happened"),
    ("It still doesn't work.", r"error|output|happened"),
    ("Please be brief.", r"summariz|summarise|which answer"),
    ("Can you give me a shorter version?", r"summariz|summarise|which answer"),
    ("What do you mean by that?", r"unclear|explain|idea"),
    ("Say that in simpler terms.", r"unclear|explain|idea"),
    ("Can you give me feedback?", r"share|feedback"),
    ("Review this.", r"share|feedback"),
    ("Can you help me?", r"working on|accomplish"),
    ("Please help.", r"working on|accomplish"),
    ("Is it done?", r"confirm|task"),
    ("Have you finished?", r"confirm|task"),
    ("I will be generating prompts for you to answer.", r"first prompt|send"),
]


def evaluate():
    results = []
    with tempfile.TemporaryDirectory() as temporary, \
            patch("chat_model.LocalChat.reply", return_value=None), \
            patch("llm.LocalLLM.get", return_value=None):
        root = Path(temporary)
        store = Store(root / "test.sqlite3")
        project = Project(root, store, lambda *args: False)
        for question, pattern in CASES:
            core = NovaCore(project, None, root / "missing.npz", lambda *args: None, lambda: False)
            answer = core.run(question)
            results.append({"question": question, "answer": answer,
                            "pass": bool(re.search(pattern, answer, re.I))})
    return {"time": time.time(), "mode": "local fallback, isolated history",
            "passed": sum(r["pass"] for r in results), "total": len(results), "cases": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Save lessons and test report in Nova data")
    args = parser.parse_args()
    report = evaluate()
    if args.publish:
        root = data_dir()
        with (root / "communication_lessons.jsonl").open("w", encoding="utf-8") as f:
            for question, answer in LESSONS:
                f.write(json.dumps({"messages": [{"role": "user", "content": question},
                    {"role": "assistant", "content": answer}]}, ensure_ascii=False) + "\n")
        (root / "communication_evaluation.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"passed": report["passed"], "total": report["total"], "mode": report["mode"]}))


if __name__ == "__main__":
    main()
