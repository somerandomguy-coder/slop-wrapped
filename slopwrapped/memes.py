"""Running jokes of the AI coding world. Add yours: name -> pattern. Only counts are kept."""
import re

YOU = {
    "make no mistakes": r"(make|with) no mistakes?",
    "ultrathink": r"ultra ?think",
    "think harder": r"think (hard|harder|deeply|step by step)",
    "you are a senior engineer": r"you are an? (senior|expert|world[- ]class|10x)",
    "are you sure?": r"are you sure",
    "still not working": r"(?:not|n'?t) work(?:ing|s)?\b|still (?:broken|failing|fails)",
    "just make it work": r"(just )?make it work",
    "continue / keep going": r"keep going|\bcontinue\b|carry on",
    "you decide": r"you decide|up to you|feel free|your call|whatever you (think|want)",
    "let it cook": r"let (him|it|them|her|me) cook|\bcooked\b|\bcooking\b",
    "one-shot it": r"one[- ]?shot",
    "make it pop": r"make it pop|more (modern|beautiful|fancy)",
    "vibe code": r"vibe[- ]?cod\w+",
    "slop": r"\bslop\b",
    "YOLO": r"\byolo\b",
}
AI = {
    "You're absolutely right": r"you(?:'re| are) (?:absolutely|completely|totally|100%) right",
    "You're right": r"you(?:'re| are) right",
    "Good catch": r"(?:good|great|nice) catch",
    "Great question": r"(?:great|good|excellent) question",
    "Perfect!": r"\bperfect[!.]",
    "production-ready": r"production[- ]ready",
    "smoking gun": r"smoking gun",
    "Now I see the issue": r"(?:now )?i (?:see|found|can see) (?:the|what the|a) (?:issue|problem|bug)",
    "root cause": r"root cause",
    "I apologize": r"i apologi[sz]e|my apologies|sorry about that",
}
_C = {side: {k: re.compile(v, re.I) for k, v in d.items()} for side, d in (("you", YOU), ("ai", AI))}


def count(side, text):
    text = text.replace("\u2019", "'")
    return {k: n for k, p in _C[side].items() if (n := len(p.findall(text)))}
