"""Bounded, non-evaluating boolean parser and explicit public query projection."""

from __future__ import annotations
import re
import math
import datetime as dt
from collections import Counter
from urllib.parse import urlsplit

GROUPS = [
    "leave loa fmla caregiving caregiver hospital absence sedgwick licencia permiso",
    "accommodation accommodations disability accessible accessibility writing ada adaptación discapacidad",
    "exits exit egress evacuation emergency salida emergencia",
    "blocked obstruction freight obstructed blocking",
    "wages wage salary earnings pay paycheck payroll overtime salario horas",
    "retaliation reprisals reprisal retaliate punished represalia",
    "termination terminated fired dismissal appeal discharged despedido",
    "attendance occurrence occurrences points point ppto tardy",
    "ethics misconduct concern concerns investigation reporting",
    "safety hazard unsafe guarding baler machinery seguridad",
    "recall recalls recalled defect warning",
    "inventory stock merchandise products product",
    "database databases sqlite sql fts5",
    "search retrieval indexing discovery",
    "space planet moon lunar nasa astronomy",
    "history historical archive archived",
    "workers employees associates coworkers employee worker associate",
    "policy procedures procedure policies guidance",
    "photo image pictures images photograph",
    "computer programming software code computing",
    "encryption privacy security cryptography",
    "transport transit railway train",
    "weather forecast climate",
    "housing rental rent tenant",
]
GROUPS = [g.split() for g in GROUPS]
SYN = {w: g for g in GROUPS for w in g}
STOP = set(
    "i a the my to this for about is was do did what can how that and an of in there if why on are when with from where am need it any help me more as be or who at we us by have has he she them they you now please vs then do".split()
)
PUBLIC = set(SYN) | set(
    "management care caregiver caregiving accommodations parental parents "
    "walmart intermittent reasonable family medical texas door open union rights compensation hours regulations manager assistance request scheduling shift schedule documentation protected retail federal childcare us california complaints complaint harassment discrimination report leave denied refusal delay timing benefits paid unpaid time off safety labor department discrimination whistleblower employment law workplace laws accommodation records machine changes changed reporting assistance filing discrimination disciplines withheld union organizing breaks breaks training hotline equipment hazardous lockout emergency pay denied regulations appeal coaching deadline public handbook personal accessible communication state fire forms testing enforcement guidance written unpaid workers produce code bananas food apples apple milk eggs salmonella outbreak childcare cameras camera body lithium battery interview interviews safety clothing lawsuit record".split()
)


def words(s):
    return re.findall(r"[^\W_]+", s.casefold(), re.UNICODE)


def tokens(s):
    return [w for w in words(s) if w not in STOP]


def public_preview(text):
    # Default deny. Never echo free text, URLs, numbers, identifiers or names from a prompt.
    stripped = re.sub(r"\S*(?:[@#:/=_\d]|\w\.\w)\S*", " ", text)
    preview = " ".join(dict.fromkeys(t for t in tokens(stripped) if t in PUBLIC))
    return preview if len(preview) <= 150 else preview[:151].rsplit(" ", 1)[0]


def domain(s):
    s = s.casefold().strip().rstrip("/")
    if (
        not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,24}(?:/[a-z0-9_-]+){0,5}", s)
        or len(s) > 150
    ):
        raise ValueError("Use a domain and optional path")
    return s


def matches(url, site):
    u = urlsplit(url)
    host, path = (site + "/").split("/", 1)
    return (u.hostname == host or (u.hostname or "").endswith("." + host)) and (
        u.path.casefold().rstrip("/") + "/"
    ).startswith("/" + path)


def parse_query(text, domains=()):
    if len(text) > 600 or len(domains) > 10:
        raise ValueError("Shorten the query")
    sites = [domain(x) for x in domains]
    parts = []
    for v in re.findall(r'"[^"]*"|[()]|[^\s()"]+', text):
        if v.lower().startswith("site:"):
            sites.append(domain(v[5:]))
        else:
            parts.append(v)
    if text.count('"') % 2 or len(parts) > 60 or len(sites) > 10:
        raise ValueError("Check quotes and query length")
    raw = " ".join(parts)
    phrases = [v.strip('"') for v in parts if v.startswith('"')]
    if any(not words(p) for p in phrases):
        raise ValueError("Empty phrase")
    explicit = any(v in ("AND", "OR", "NOT", "(", ")") for v in parts)
    # Adjacent bare terms imply AND only inside an explicit Boolean expression.
    out = []
    ops = []
    prec = {"OR": 1, "AND": 2, "NOT": 3, "(": 0}
    prev = False
    positive = []

    def push(op):
        while ops and prec[ops[-1]] >= prec[op] and op != "NOT":
            out.append(ops.pop())
        ops.append(op)

    if explicit:
        for i, v in enumerate(parts):
            if prev and v not in ("AND", "OR", ")"):
                push("AND")
            if v == "(":
                ops.append(v)
            elif v == ")":
                while ops and ops[-1] != "(":
                    out.append(ops.pop())
                if not ops or not prev:
                    raise ValueError("Unbalanced expression")
                ops.pop()
            elif v in prec:
                if v != "NOT" and not prev:
                    raise ValueError("Missing left term")
                push(v)
            else:
                out.append(tuple(words(v)))
                if "NOT" not in ops:
                    positive.append(v)
            prev = v not in prec
        if "(" in ops or not prev:
            raise ValueError("Incomplete expression")
        out.extend(reversed(ops))
    else:
        positive = parts
    core = " ".join(positive)
    terms = list(dict.fromkeys(tokens(core) or words(core)))
    if not terms and not sites:
        raise ValueError("Enter a topic or domain")

    def accept(s):
        corpus = " " + " ".join(words(s)) + " "
        if not explicit:
            return all(" " + " ".join(words(p)) + " " in corpus for p in phrases)
        stack = []
        for x in out:
            if isinstance(x, tuple):
                stack.append(" " + " ".join(x) + " " in corpus)
            elif x == "NOT":
                stack.append(not stack.pop())
            else:
                b, a = stack.pop(), stack.pop()
                stack.append(a and b if x == "AND" else a or b)
        return stack == [True]

    return raw, sites, terms, accept


def expand(terms):
    return list(dict.fromkeys(x for w in terms for x in SYN.get(w, [w])))[:100]


def vector(text):
    c = Counter(tokens(text))
    for w, n in list(c.items()):
        if w in SYN:
            c["@" + SYN[w][0]] += n * 1.65
        if len(w) > 5:
            for i in range(len(w) - 3):
                c["~" + w[i : i + 4]] += 0.14
    return {k: math.log1p(v) for k, v in c.items()}


def cosine(a, b):
    if isinstance(a, dict):
        dot = sum(x * b.get(k, 0) for k, x in a.items())
        a, b = a.values(), b.values()
    else:
        if len(a) != len(b):
            return 0
        dot = sum(x * y for x, y in zip(a, b))
    return dot / (math.sqrt(sum(x * x for x in a) * sum(y * y for y in b)) or 1)


def related(terms):
    groups = list(dict.fromkeys(SYN[w][0] for w in terms if w in SYN))
    topic = " ".join(groups[:3] or terms[:4])
    return [
        f"What changed over time for {topic}?",
        f"Which primary sources explain {topic}?",
        f"What experiences differ for {topic}?",
    ]


def day(d):
    return dt.date.fromisoformat(str(d)[:10]).isoformat() if d else ""
