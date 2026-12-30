from .knowledge import words
from .storage import dataset

PLU = [
    ("Banana", 4011, "R09"),
    ("Strawberries", 4250, "R11"),
    ("Raspberries", 4054, "R11"),
    ("Blackberries", 4239, "R11"),
    ("Blueberries", 4240, "R11"),
    ("Cherries", 3357, "R11"),
    ("Yellow peaches", 3116, "R11"),
    ("Tangerines / mandarins", 4055, "R11"),
    ("Regular apricots", 3302, "R11"),
    ("Red seedless watermelon", 4032, "R11"),
    ("White honeydew", 4034, "R11"),
    ("Cantaloupe", 4049, "R11"),
    ("Red cherry tomatoes", 4796, "R11"),
    ("Regular tomatoes", 4778, "R11"),
    ("Green bell peppers", 4065, "R11"),
    ("Green cucumber", 4062, "R11"),
    ("Yellow corn", 4078, "R11"),
    ("Zucchini", 4067, "R11"),
    ("Green peas", 4674, "R11"),
]
CONTACTS = [
    ("US emergency • immediate danger", "911", "C06"),
    ("Walmart attendance • report an absence", "1-800-775-5944", "W04"),
    ("Walmart Ethics", "1-800-963-8442", "W04"),
    ("Walmart One and benefits", "1-800-421-1362", "W04"),
    ("Wage and Hour • pay", "1-866-487-9243", "C01"),
    ("OSHA • safety", "1-800-321-6742", "C03"),
    ("EEOC • discrimination", "1-800-669-4000", "C02"),
    ("EEOC • TTY", "1-800-669-6820", "C02"),
    ("NLRB • collective activity", "1-844-762-6572", "C04"),
]


def lookup(rows, q, employer="Walmart"):
    sources = {x["source_id"]: x for x in dataset("sources")}

    def clean(s):
        return {
            t.removesuffix("s")
            for t in words(s)
            if t not in ["code", "plu", "phone", "number", "an", "a", "for", "us"]
        }

    tokens = clean(q)
    return [
        dict(name=n, value=str(v), source=s, url=sources[s]["url"])
        for n, v, s in rows
        if (s != "W04" or employer == "Walmart")
        and (
            not q or tokens.intersection(clean(n)) or str(v).replace("-", "") in q.replace("-", "")
        )
    ]


def next_steps(path, facts, q, result):
    """Only curated contacts can create a dial or navigation action."""
    family = path.label == "Family caregiving"
    leave = family or path.label == "Medical or intermittent leave"
    if not (leave or path.label in {"Attendance and PPTO", "Report an absence", "PTO"}):
        return []
    if q.as_of or q.authority or q.overlay:
        return []
    approved = {
        x["source_id"]: x
        for x in dataset("sources")
        if x["enabled"]
        and x["employer"] in ("*", q.employer)
        and result["excluded"].get(x["source_id"]) in (None, "below top five or no activation")
    }
    steps = []

    def step(title, text):
        row = dict(title=title, text=text, links=[])
        steps.append(row)
        return row

    def ref(row, code, label):
        if code in approved:
            row["links"].append(dict(label=label, url=approved[code]["url"]))

    if facts.reported:
        absence = step(
            "Keep your confirmation",
            "Save the date, time and confirmation number. Ask your location to check the report if anything looks wrong.",
        )
    else:
        absence = step(
            "Report the absence",
            "Follow your usual call-in process promptly and keep the confirmation. Ask your location for help if you can’t use it.",
        )
    if q.employer == "Walmart" and "W04" in approved:
        _, number, _ = next(row for row in CONTACTS if row[0].startswith("Walmart attendance"))
        absence["phone"] = number
        ref(absence, "W04", "Walmart phone directory")
    if leave or path.label == "Report an absence":
        extra = step(
            "Ask about family leave" if family else "Ask about leave separately",
            "Ask the leave team how to open or update a case and what paperwork is due. Reporting an absence alone does not confirm leave approval.",
        )
        if q.employer == "Walmart" and "W11" in approved:
            extra["links"].append(
                dict(label="OneWalmart leave portal · sign-in", url="https://one.walmart.com/LOA")
            )
        ref(
            extra,
            "F04" if family else "F05",
            "Family care guidance" if family else "Leave notice guidance",
        )
    return steps
