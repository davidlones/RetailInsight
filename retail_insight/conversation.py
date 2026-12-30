"""Deterministic draft details. Read only the messages the worker explicitly sends.

Dates are anchored to the device calendar day on each turn. Avoid inserting diagnoses,
identifiers, employment classifications or unsupported claims into an editable letter.
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta

from pydantic import Field

from . import labor
from .storage import Input, check


class Turn(Input):
    text: str = Field(min_length=1, max_length=1500)
    day: date | None = None


def messages(q):
    turns = [*getattr(q, "prior", []), Turn(text=q.question, day=getattr(q, "local_date", None))]
    text = "\n".join(t.text for t in turns)
    check(
        len(text.encode()) <= 3000,
        "This conversation is full. Copy your draft and start a new question.",
    )
    return turns, text


def route(turns, text):
    """Preserve the initiating need across short answers. Prioritize immediate hazards."""
    original = labor.match(turns[0].text)
    paths = labor.match(text)
    if len(turns) > 1 and original:
        urgent = {"Exit obstruction", "Equipment hazard", "Workplace safety"}
        lead = next((p for p in paths if p.label in urgent), original[0])
        paths = [lead] + [p for p in paths if p.label != lead.label]
    return paths


RELATIVE = re.compile(
    r"\b(?:my|our)\s+((?:step|grand)?(?:mother|father|mom|dad)|mum|parent|wife|husband|spouse|"
    r"partner|son|daughter|child|brother|sister|grandma|grandpa)(?:-in-law)?\b",
    re.I,
)
DAY = re.compile(
    r"\b(day after tomorrow|tomorrow|today|(?:next |this )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b",
    re.I,
)
CLOCK = r"(?:1[0-2]|0?[1-9])(?::[0-5]\d)?\s*(?:a\.?m|p\.?m)\b|(?:[01]\d|2[0-3]):[0-5]\d\b|noon\b|midnight\b"
START = re.compile(
    r"(?:^|(?:my )?shift (?:is |starts? |begins? )?(?:at |from )?|i (?:go in|work|start)(?: at| from)? |scheduled (?:at|for|from) )("
    + CLOCK
    + r")",
    re.I,
)


def last_match(pattern, text):
    choices = [
        m
        for m in pattern.finditer(text)
        if not re.search(r"\b(?:not|isn't|isn’t|except)\s*$", text[: m.start()], re.I)
    ]
    return choices[-1] if choices else None


@dataclass
class Details:
    relation: str = ""
    day: str = ""
    time: str = ""
    frequency: str = ""
    overnight: bool = False
    reported: bool = False
    written: bool = False


def details(turns):
    out = Details()
    for i, turn in enumerate(turns):
        text = turn.text.lower().replace("’", "'")
        if m := last_match(RELATIVE, text):
            out.relation = m[1].lower()
        if m := last_match(DAY, text):
            word = m[1].lower()
            # A day describing only a hospital visit isn't automatically a missed shift.
            if re.search(
                r"\boff\b|miss|shift|absen|need (?:time|to be)|call (?:in|out)|can't (?:come|work)",
                text,
            ) or (i and (m.start() < 10 or "instead" in text)):
                out.day = word.capitalize() if word.endswith("day") and word != "today" else word
                if turn.day and word in ("today", "tomorrow", "day after tomorrow"):
                    offset = ("today", "tomorrow", "day after tomorrow").index(word)
                    check((date.max - turn.day).days >= offset)
                    actual = turn.day + timedelta(days=offset)
                    calendar = (
                        actual.strftime("%A, %B ") + str(actual.day) + ", " + str(actual.year)
                    )
                    out.day = (
                        calendar
                        if turns[-1].day and turns[-1].day != turn.day
                        else f"{word} ({calendar})"
                    )
        if m := last_match(START, text):
            out.time = re.sub(r"\s*([ap])\.?m$", lambda x: " " + x[1].upper() + "M", m[1])
        elif i and (m := re.fullmatch(r"(?:at |from )?(" + CLOCK + r")[.!]?", text)):
            out.time = m[1].upper()
        if re.search(
            r"\b(one (?:day|shift)|single (?:day|shift)|just (?:tomorrow|today|one|the one)|only (?:tomorrow|one)|once|one.time)\b|not recurring",
            text,
        ):
            out.frequency = "once"
        elif re.search(
            r"\b(recurring|more shifts|intermittent|ongoing care|multiple days|every week)\b", text
        ) and not re.search(r"no[t]? (?:more|intermittent|ongoing)", text):
            out.frequency = "recurring"
        if re.search(r"\bovernight\b|continuing treatment", text):
            out.overnight = True  # The question was addressed, not a finding about care.
        if re.search(
            r"\b(?:i (?:already )?(?:called (?:in|out)|reported (?:it|the absence|my absence))|already reported|got (?:a |my )?confirmation)\b",
            text,
        ) and not re.search(r"haven't|didn't|not yet", text):
            out.reported = True
        if "in writing" in text or "written instructions" in text:
            out.written = True
    return out


def compose(path, turns):
    f = details(turns)
    when = (
        (" " if f.day.startswith(("tomorrow", "today", "this ", "next ")) else " on ") + f.day
        if f.day
        else ""
    )
    shift = (" for my " + f.time + " shift") if f.time else ""
    ask, draft = path.ask, path.draft
    suffix = " Please respond in writing." if f.written else ""
    if path.label in ("Family caregiving", "Report an absence", "Medical or intermittent leave"):
        who = (
            f" to care for my {f.relation}"
            if f.relation
            else (" for family care" if path.label == "Family caregiving" else "")
        )
        if path.label == "Report an absence":
            draft = (
                ("I reported my absence" if f.reported else "I need to report an absence")
                + when
                + shift
                + "."
            )
        else:
            draft = "I need time off" + when + shift + who + "."
        if f.frequency == "once":
            draft += " I expect to miss one shift."
        if f.frequency == "recurring":
            draft += " I may need recurring time off. Please explain how to record each absence."
        if f.reported:
            draft += " Please confirm receipt of my absence report."
        else:
            draft += " Please confirm how I should report this absence."
        draft += " Who can help me request leave, and what forms and deadlines apply?" + suffix
        questions = []
        if not f.day:
            questions.append("Which date do you need off?")
        if not f.time:
            questions.append("What time does your shift start?")
        if not f.frequency:
            questions.append("Is it one shift, or might you need recurring time off?")
        if not f.overnight and path.label != "Report an absence":
            questions.append(
                "Does the care involve an overnight stay or continuing treatment? No diagnosis is needed here."
            )
        if not f.reported:
            questions.append("Have you reported the absence through your usual channel?")
        ask = (
            " ".join(questions[:2])
            or "What else would you like to clarify or change in your request?"
        )
    elif path.label == "Accessible communication" and f.written:
        draft = (
            "I need written instructions to follow this process. Please explain the steps, "
            "deadlines and who can help me in writing. How can I request this adjustment?"
        )
        ask = "Which process do you need help with? Is there a deadline or meeting coming up?"
    elif f.day or f.time:
        draft = draft.replace("[shift]", "my shift" + when + (" at " + f.time if f.time else ""))
        if f.day:
            draft = draft.replace("for [date]", "for " + f.day).replace("on [date]", when.strip())
    return dict(draft=draft, clarify=ask, submitted=False)
