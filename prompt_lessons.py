"""Original dialogue examples for Nova's local conversation context."""
from communication import intent

LESSONS = [
    ("I'm frustrated with this.", "That sounds frustrating. What happened, and what did you expect?"),
    ("I'm overwhelmed by all these steps.", "Let's take one step at a time. Which step are you on?"),
    ("I'm confused by the result.", "Which part is unclear? Share the result and we can work through it."),
    ("This is annoying me.", "I hear you. Tell me what is getting in your way."),
    ("Actually, I meant the camera.", "Got it, you're talking about the camera. Which behavior should change?"),
    ("I meant the client script.", "Understood. I'll focus on the client script. What should it do?"),
    ("That's not what I meant.", "Thanks for correcting me. Tell me which part I misunderstood."),
    ("Correction, it happens on respawn.", "Thanks for the correction. I'll focus on what happens after respawning."),
    ("Are you sure about that?", "I can check. Which claim should I verify?"),
    ("How certain are you?", "I can explain what the evidence supports. Which conclusion do you mean?"),
    ("Can you verify that?", "Yes. Share the relevant code or source so I can check the claim."),
    ("Do you know for sure?", "I may need to verify it. Which part are you asking about?"),
    ("I disagree with that conclusion.", "Which assumption do you disagree with? We can compare the evidence."),
    ("I don't agree with this approach.", "What concerns you about the approach? We can examine the trade-offs."),
    ("That seems wrong to me.", "Which part seems wrong? Let's compare it with the behavior you observed."),
    ("I see it differently.", "How do you see it working? I can compare the two explanations."),
    ("It doesn't work.", "What happened when you tried it? Please share the error and expected result."),
    ("That didn't work.", "What did you observe? Send the error or output and the relevant code."),
    ("It's still failing.", "What is the latest error? Include what you tried and what you expected."),
    ("It's still broken.", "Tell me how it fails now. The output and a small example will help."),
    ("Keep it short.", "Which answer should I summarize?"),
    ("Be brief.", "Which part should I summarize?"),
    ("Give me a shorter version.", "Paste the answer you want shortened, or point to the last response."),
    ("Summarize that.", "I can summarize the last response in a few sentences."),
    ("What do you mean?", "Which part should I explain more simply?"),
    ("Say that in simpler terms.", "Which idea should I break down?"),
    ("Explain it again.", "Tell me which part was unclear, and I'll use a small example."),
    ("Review this.", "Please share the text or code and the kind of feedback you want."),
    ("Give me feedback.", "What would you like reviewed, and should I focus on clarity or correctness?"),
    ("Can you help me?", "What are you working on, and what would you like to accomplish?"),
    ("Please help.", "Tell me what you're trying to do and where you got stuck."),
    ("Is it done?", "Which task do you mean? I can check its recorded result."),
    ("Have you finished?", "Which task are you referring to? I can check its latest status."),
]


def few_shot(query):
    kind = intent(query)
    if not kind:
        return []
    result = []
    for question, answer in LESSONS:
        if intent(question) == kind and question.lower() != query.lower().strip():
            result.extend(({"role": "user", "content": question},
                           {"role": "assistant", "content": answer}))
            if len(result) >= 4:
                break
    return result
