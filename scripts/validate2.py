import re
ALLOWED = {"name", "appName", "count", "days", "percent", "resumeTitle", "justCompleted", "milestone"}
PH = re.compile(r"\{(\w+)\}")
TAG = re.compile(r"<[^<>\s]+>")
BANNED = re.compile(r"\b(stupid|idiot|hate|kill|dead|die|fat|lazy|loser)\b", re.I)
JOKE = re.compile(r"(lol|haha|😂|🤣)", re.I)
SIT_ALLOWED = {
    "streak": {"name", "days"}, "resume": {"name", "resumeTitle", "percent"},
    "completed": {"name", "justCompleted"}, "milestone": {"name", "milestone"},
    "count": {"name", "count"}, "briefing": {"name", "count"}, "firstVisit": {"name", "appName"},
}
SIT_REQUIRED = {"streak": {"days"}, "resume": {"resumeTitle"}, "completed": {"justCompleted"},
                "milestone": {"milestone"}, "count": {"count"}, "briefing": {"count"}, "firstVisit": {"appName"}}
# slot rules (v2): times of day in text must match the slot (morning 5-12, afternoon 12-17,
# evening 17-20, night 20-23, lateNight 23-5, anytime = no time-of-day words)
SLOT_FORBID = {
    "morning": r"\b(afternoon|evening|night|tonight|midnight|late)\b",
    "afternoon": r"\b(morning|evening|night|tonight|midnight|late)\b",
    "evening": r"\b(morning|afternoon|night|midnight|late)\b",
    "night": r"\b(morning|afternoon|midnight|good evening)\b|(?<!late )\bevening\b",
    "lateNight": r"\b(morning|afternoon|evening)\b",
    "anytime": r"\b(morning|afternoon|evening|night|tonight|midnight|sunrise|sunset|dawn|dusk)\b",
}
SLOT_RE = {k: re.compile(v, re.I) for k, v in SLOT_FORBID.items()}
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
DIGIT = re.compile(r"\d")
AMPM = re.compile(r"\b(am|pm|a\.m\.|p\.m\.)\b", re.I)


def validate(text, sit="timeOfDay", app="generic", slot=None):
    """Return (ok, reason). slot=None skips slot checks (v1 behaviour)."""
    t = text.strip()
    if not 6 <= len(t) <= 70:
        return False, "length"
    if TAG.search(t):
        return False, "control_tag_leak"
    if any(c in t for c in "%@~") or "  " in t:
        return False, "bad_chars"
    if t.count('"') % 2 or t.count("{") != t.count("}"):
        return False, "unbalanced"
    phs = PH.findall(t)
    allowed = SIT_ALLOWED.get(sit, {"name"})
    if any(p not in allowed for p in phs):
        return False, "bad_placeholder"
    if len(phs) != len(set(phs)):
        return False, "repeated_placeholder"
    if not SIT_REQUIRED.get(sit, set()).issubset(phs):
        return False, "missing_required_placeholder"
    if BANNED.search(t):
        return False, "banned_word"
    if not re.search(r"[A-Za-z.!?)\"}]$", t):
        return False, "truncated"
    if re.search(r"\b(\w+)\s+\1\s+\1\b", t, re.I):
        return False, "repetition"
    if t.count("!") > 2:
        return False, "too_many_exclamations"
    if (app == "finance" or sit.startswith("holiday_")) and JOKE.search(t):
        return False, "unsafe_tone"
    bare = PH.sub("", t)
    if DIGIT.search(bare) or AMPM.search(bare):
        return False, "digit_or_clock"
    if slot is not None:
        if slot not in SLOT_RE:
            return False, "unknown_slot"
        if SLOT_RE[slot].search(bare):
            return False, "wrong_slot"
    if sit.startswith("day_"):
        d = sit[4:]
        for x in DAYS:
            if x != d and re.search(r"\b" + x + r"\b", bare, re.I):
                return False, "wrong_day"
    return True, "ok"
