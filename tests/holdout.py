"""Transfer check with independently worded prompts. No model completion is necessary."""

import json
from pathlib import Path

from retail_insight import knowledge as k
from retail_insight import storage as s

Path("evidence").mkdir(exist_ok=True)
cases = """F01|Mom starts cancer treatment next week. Can I take her there?
F05|Do I have to say FMLA the first time I call in?
F04|My spouse is being admitted overnight and needs me.
F07|My hearing loss makes the pre-shift huddle hard to follow.
F06|I have a disability and asked to use a stool at the counter.
S02|The cardboard crusher starts even with its gate open.
S04|Pallets are in the way of the emergency exit.
S05|Where do I find the chemical safety data sheet?
S03|Someone asked me to clear a jammed conveyor.
S07|I complained about a hazard and had my hours cut.
F11|Can I organize a petition for more breaks?
F17|Can employees talk about their hourly pay on lunch?
F13|My union rep wants to attend the disciplinary interview.
F14|Does time and a half apply if I work 46 hours?
F15|I have to tidy the store after punching out.
T07|What is the Texas deadline for filing a wage claim?
T06|I got laid off in Texas and need income help.
T03|Where does Texas take discrimination complaints?
W02|How do I escalate a problem above my supervisor?
W10|I used protected paid time and the occurrence is still showing.
W11|Can I book a paid vacation for next month?
W12|I need help swapping shifts.
W04|I am sick and need to report an absence.
F08|They fired me after I reported sexual harassment.
F18|A customer keeps using racial slurs at me.
F09|How can I file an EEOC discrimination complaint?
C03|Who at OSHA can I contact with a safety issue?
C01|Where can I call about a wage discrepancy?
S06|How can I make a confidential safety complaint?
F19|How are FMLA hours counted for intermittent absences?"""
data = []
with s.database() as db:
    for row in cases.splitlines():
        expected, q = row.split("|")
        a = k.assist(db, k.Question(question=q, jurisdiction="TX"))
        ids = [r["id"] for r in a["hits"]]
        data.append(
            dict(
                question=q,
                expected=expected,
                top=ids,
                hit=expected in ids,
                top1=ids[:1] == [expected],
                ms=a["ms"],
                semantic=a["semantic"],
            )
        )
        Path("evidence/holdout.json").write_text(json.dumps(data, indent=2))
print(len(data), sum(r["hit"] for r in data))
