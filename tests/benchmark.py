"""Fixed, single expected reference per question. No test logic in the search engine."""

import json
from pathlib import Path

from retail_insight import knowledge as k
from retail_insight import storage as s

Path("evidence").mkdir(exist_ok=True)
QUESTIONS = """F01|My dad is in hospital. How do I take tomorrow off to help him?
F07|I need someone to explain this process in writing because of a medical condition.
S02|My manager wants me to use a baler with a broken safety sensor.
S04|Freight is blocking the emergency exit again.
S07|I reported a safety issue last week and now my schedule has changed.
F17|Can my coworkers and I discuss our wages?
W10|Will using PPTO remove my attendance point?
F05|What notice do I give for unexpected family leave?
F19|How do I track intermittent leave?
F06|I need an accommodation for my disability.
F15|My supervisor has me finish cleaning after I clocked out.
F14|I worked 45 hours last week. Is that overtime?
T07|I was shorted on my Texas paycheck.
T06|I lost my job. Where can I apply for unemployment?
T03|Is there a Texas agency for employment discrimination?
F18|Someone at work keeps making sexual remarks.
F10|Is there an EEOC discrimination charge deadline?
F08|I complained about racial harassment and then got fired.
S05|There is an unlabeled chemical in receiving.
S03|The machine is jammed. Who handles lockout?
F13|May I have a union representative at an investigatory interview?
F11|Can coworkers sign a petition together?
W02|How can I appeal a write-up?
W11|I want to take paid time off for vacation.
W04|Who should I call to report an absence?
W12|Can I change my scheduled shift?
W02|Where can I report an ethics concern?
C01|Who can I contact about unpaid work?
C03|Who can I contact for a safety complaint?
S04|Do boxes count as an obstruction in a fire door?
F01|My dad has surgery. Can I care for him?
S02|The compactor interlock does not work.
T01|Can I appeal a Texas wage claim?
F09|How do I file a charge of discrimination?
F12|Is organizing with others about bad conditions protected?
F07|Is there a way to ask for an interpreter?"""
db = s.database()
out = []
for j, line in enumerate(QUESTIONS.splitlines()):
    expected, q = line.split("|")
    a = k.assist(db, k.Question(question=q, jurisdiction="TX", model=j in [0, 2, 6]))
    got = [h["id"] for h in a["hits"]]
    out.append(
        dict(
            expected=expected,
            question=q,
            top=got,
            hit=expected in got,
            top1=got[:1] == [expected],
            ms=a["ms"],
            semantic=a["semantic"],
            model={
                key: v
                for key, v in a.get("inference", {}).items()
                if key not in ("answer", "question")
            },
        )
    )
    print(j, expected, got, a["ms"], out[-1]["model"], flush=True)
    Path("evidence/quality.json").write_text(json.dumps(out, indent=2))
print("hits", sum(x["hit"] for x in out), len(out))
