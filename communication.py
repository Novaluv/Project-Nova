"""Local conversation strategies for common human follow-ups."""
import re

SOURCES = (
    ("The Art of Conversation: Twelve Golden Rules", "https://www.gutenberg.org/ebooks/63995"),
    ("Plain language guide series", "https://digital.gov/guides/plain-language"),
)

# These are original response patterns, informed by the linked reading.
PATTERNS = (
    ("frustration", r"\b(frustrat\w*|annoy\w*|overwhelm\w*|confus(?:ed|ing)|lost)\b"),
    ("correction", r"^\s*(actually\b|correction\b|i meant\b|that(?:'s| is) (?:wrong|not what i meant))"),
    ("uncertainty", r"\b(are you sure|how sure|how certain|do you know for sure|can you verify|double.check that)\b"),
    ("disagreement", r"^\s*(i disagree|i (?:don'?t|do not) agree|that seems wrong|i see it differently)\b"),
    ("failure", r"\b(it (?:still )?(?:doesn'?t|does not) work|that (?:didn'?t|did not) work|still (?:broken|failing))\b"),
    ("brief", r"\b(keep it short|be brief|more concise|shorter version|summari[sz]e that)\b"),
    ("clarify", r"\b(what do you mean|say that (?:more )?simply|simpler terms|explain (?:that |it )?again)\b"),
    ("feedback", r"^\s*(give me feedback|can you give me feedback|please critique|review this)\s*[.!?]*$"),
    ("help", r"^\s*(help me|can you help(?: me)?|please help|fix it)\s*[.!?]*$"),
    ("status", r"^\s*(is it done|are we done|did you finish|have you finished)\s*[.!?]*$"),
)


def intent(text):
    if text.lstrip().startswith("/"):
        return None
    if re.match(r"^\s*(?:(?:can|could|would|will)\s+you\s+|please\s+)?"
                r"(create|build|write|make|add|implement|edit|replace|update)\b", text, re.I):
        return None
    for name, pattern in PATTERNS:
        if re.search(pattern, text, re.I):
            return name
    return None


def last_reply(history):
    return next((row.get("body", "").strip() for row in reversed(list(history))
                 if row.get("role") == "assistant" and row.get("body", "").strip()), "")


def reply(text, history=()):
    kind = intent(text)
    if kind == "frustration":
        return ("That sounds frustrating. Let's take it one step at a time. "
                "Which part is causing trouble, and what did you expect to happen?")
    if kind == "correction":
        return ("Thanks for correcting me. I'll use your latest description. "
                "Could you point out the detail I should change if it isn't clear from your correction?")
    if kind == "uncertainty":
        return ("I can check the claim against the relevant code or a source. "
                "Which part should I verify, and is there an error or example to compare?")
    if kind == "disagreement":
        return ("Let's examine the difference. Which assumption or conclusion do you disagree with? "
                "I can compare it with your evidence.")
    if kind == "failure":
        return ("What happened when you tried it? Please share the error or output, "
                "what you expected, and the relevant code.")
    if kind == "brief":
        previous = last_reply(history)
        if previous and "\n" not in previous[:200]:
            sentences = re.split(r"(?<=[.!?])\s+", previous)
            return " ".join(sentences[:2])[:350]
        return "Which answer should I summarize? Paste it here if it isn't in this conversation."
    if kind == "clarify":
        previous = last_reply(history)
        if previous:
            return ("Which part of my last explanation was unclear? "
                    "I can explain that part with a small example.")
        return "Which idea should I explain in simpler terms?"
    if kind == "feedback":
        return ("Please share the text or code and tell me what kind of feedback you want, "
                "such as clarity, correctness, or performance.")
    if kind == "help":
        return "What are you working on, and what would you like to accomplish?"
    if kind == "status":
        return ("I can't confirm completion from that message alone. "
                "Which task do you mean? I can check its latest recorded result.")
    return None
