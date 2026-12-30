"""Permission-aware request catalog, shared by the loopback service and local CLI."""

import base64
import datetime as dt
import json
import sqlite3
from dataclasses import dataclass
from typing import Literal, get_type_hints

from pydantic import BaseModel, Field

from . import discovery, VERSION, conversation, directory, inventory, labor, models
from . import providers as p
from . import research as r
from .knowledge import Assistance, Question, assist, search
from .storage import (
    Input,
    Record,
    audit,
    check,
    dataset,
    history,
    latest,
    put,
    records,
    save,
)

ROLES = ["viewer", "private", "contributor", "reviewer", "administrator", "owner"]


@dataclass
class Caller:
    db: sqlite3.Connection
    role: str
    actor: str
    workspace: str = ""

    def require(self, level):
        if self.role not in ROLES or ROLES.index(self.role) < ROLES.index(level):
            raise PermissionError()


class Empty(Input):
    pass


class Lookup(Input):
    query: str = Field(default="", max_length=300)
    employer: str = Field(default="Walmart", max_length=64)
    similar: str = ""


class Key(Input):
    id: str = Field(max_length=64)


class Revision(Key):
    revision: int = 0


class Change(Revision):
    action: Literal["delete", "disable", "restore"]
    current: int


class Review(Key):
    action: Literal["reviewed", "rejected", "approved"]
    comment: str = Field(min_length=1, max_length=800)


class Upload(Input):
    name: str = Field(max_length=180)
    data: str = Field(max_length=2050000)


class Config(Input):
    language: str
    embedding: str


class Result(BaseModel):
    model_config = {"extra": "allow"}
    status: str = "IMPLEMENTED"


class SearchResult(Result):
    hits: list[dict]
    direct: list[dict]
    excluded: dict[str, str]
    evidence: str
    tokens: int
    ms: int
    semantic: bool


class Items(Result):
    items: list[dict] = []


class Draft(Result):
    draft: str


class Document(Result):
    record: dict


class ClientOnly(Result):
    operation: str
    boundary: str = "Web Crypto on device only"


REGISTRY = {}


def tool(role="viewer", output=Result):
    def register(f):
        REGISTRY[f.__name__] = (role, get_type_hints(f)["q"], output, f)
        return f

    return register


def invoke(c, name, args):
    check(name in REGISTRY, "Unknown function")
    role, typ, result, fn = REGISTRY[name]
    c.require(role)
    return result.model_validate(fn(c, typ.model_validate(args))).model_dump(mode="json")


def schema(c):
    defs = {}
    paths = {}

    def ref(cls):
        s = cls.model_json_schema(ref_template="#/components/schemas/{model}")
        defs.update(s.pop("$defs", {}))
        defs[cls.__name__] = s
        return {"$ref": "#/components/schemas/" + cls.__name__}

    for name, (role, arg, res, fn) in REGISTRY.items():
        paths["/call/" + name] = {
            "post": dict(
                operationId=name,
                description=fn.__doc__ or name.replace("_", " "),
                **{"x-minimum-role": role},
                requestBody={
                    "required": True,
                    "content": {"application/json": {"schema": ref(arg)}},
                },
                responses={
                    "200": {
                        "description": "Validated result",
                        "content": {"application/json": {"schema": ref(res)}},
                    },
                    "403": {"description": "Role denied"},
                },
            )
        }
    return dict(
        openapi="3.1.0",
        info=dict(title="Retail Insight", version=VERSION),
        paths=paths,
        components=dict(
            schemas=defs,
            securitySchemes={
                "tab": {"type": "apiKey", "name": "X-RI-Session", "in": "header"},
                "csrf": {"type": "apiKey", "name": "X-RI-CSRF", "in": "header"},
                "session": {"type": "apiKey", "in": "cookie", "name": "ri_<tab>"},
            },
        ),
        security=[dict(tab=[], csrf=[], session=[])],
    )


@tool()
def session_info(c, q: Empty):
    ps = p.all_providers(c.db)
    return dict(
        role=c.role,
        actor=c.actor,
        version=VERSION,
        employers=list(dict.fromkeys(["Walmart"] + [v["employer"] for v in ps])),
        topics=[x.label for x in labor.PATHS],
        slots=p.SLOTS,
        capabilities=p.CAPS,
        models=models.model_names(c.db),
    )


class ActionLink(BaseModel):
    label: str
    url: str


class NextStep(BaseModel):
    title: str
    text: str
    phone: str | None = None
    links: list[ActionLink]


class Answer(SearchResult):
    actions: list[NextStep]
    draft: str
    step: str
    clarify: str
    reported: str
    submitted: Literal[False]
    topics: list[str]
    limits: str


@tool(output=Answer)
def ask(c, q: Assistance):
    """Use only supplied messages. Prior turns and local calendar dates are optional."""
    return assist(c.db, q)


@tool(output=SearchResult)
def search_knowledge(c, q: Question):
    return search(c.db, q)


@tool(output=SearchResult)
def search_policy(c, q: Question):
    return search(c.db, q, ["employer", "contribution"])


@tool(output=SearchResult)
def search_regulations(c, q: Question):
    return search(c.db, q, ["regulation"])


@tool(output=SearchResult)
def search_labor_law(c, q: Question):
    return search(c.db, q, ["legislation"])


@tool(output=SearchResult)
def search_employer_guidance(c, q: Question):
    return search(c.db, q, ["employer"])


@tool(output=SearchResult)
def preview_context(c, q: Question):
    return search(c.db, q.model_copy(update={"model": False}))


@tool()
def compare_retrieval_results(c, q: Question):
    check(q.overlay, "Provide a candidate context")
    return dict(
        before=search(c.db, q.model_copy(update={"overlay": None, "model": False})),
        after=preview_context(c, q),
    )


@tool(output=Items)
def lookup_plu(c, q: Lookup):
    return dict(items=directory.lookup(directory.PLU, q.query))


@tool(output=Items)
def lookup_contact(c, q: Lookup):
    return dict(items=directory.lookup(directory.CONTACTS, q.query, q.employer))


@tool()
def search_recalls(c, q: Lookup):
    return inventory.recalls(q.query)


@tool(output=Items)
def search_reddit(c, q: p.Community):
    return p.reddit(q)


@tool(output=Items)
def search_inventory(c, q: Lookup):
    return p.execute(c.db, q.employer, "search_inventory", q.query, q.similar)


@tool(output=Items)
def search_product(c, q: Lookup):
    return p.execute(c.db, q.employer, "search_product", q.query, q.similar)


@tool(output=Items)
def lookup_upc(c, q: Lookup):
    return p.execute(c.db, q.employer, "lookup_upc", q.query)


@tool(output=Items)
def lookup_sku(c, q: Lookup):
    return p.execute(c.db, q.employer, "lookup_sku", q.query)


@tool(output=Items)
def get_schedule(c, q: Lookup):
    return p.execute(c.db, q.employer, "get_schedule")


@tool(output=Items)
def get_attendance(c, q: Lookup):
    return p.execute(c.db, q.employer, "get_attendance")


@tool(output=Items)
def get_pto_balance(c, q: Lookup):
    return p.execute(c.db, q.employer, "get_pto_balance")


@tool(output=Items)
def get_ppto_balance(c, q: Lookup):
    return p.execute(c.db, q.employer, "get_ppto_balance")


@tool(output=Items)
def get_leave_status(c, q: Lookup):
    return p.execute(c.db, q.employer, "get_leave_status")


@tool(output=Items)
def get_case_status(c, q: Lookup):
    return p.execute(c.db, q.employer, "get_case_status")


def draft(q, topic=""):
    turns, text = conversation.messages(q)
    path = (
        next((x for x in labor.PATHS if x.label == topic), None)
        or (conversation.route(turns, text) or [labor.GENERAL])[0]
    )
    return dict(**conversation.compose(path, turns), reported=text)


@tool(output=Draft)
def draft_assistance_request(c, q: Assistance):
    return draft(q)


@tool(output=Draft)
def draft_accommodation_request(c, q: Assistance):
    return draft(q, "Accessible communication")


@tool(output=Draft)
def draft_safety_report(c, q: Assistance):
    return draft(q, "Workplace safety")


@tool(output=Draft)
def draft_appeal(c, q: Assistance):
    return draft(q, "Discipline and appeals")


@tool(output=ClientOnly)
def create_private_incident(c, q: Empty):
    """Client contract only. Never send incident fields to this endpoint."""
    return dict(operation="create_private_incident", status="RUN ON DEVICE")


@tool(output=ClientOnly)
def retrieve_private_timeline(c, q: Empty):
    return dict(operation="retrieve_private_timeline", status="RUN ON DEVICE")


@tool(output=ClientOnly)
def export_private_records(c, q: Empty):
    return dict(operation="export_private_records", status="RUN ON DEVICE")


@tool(output=Items)
def sources(c, q: Empty):
    return dict(items=dataset("sources"))


@tool(output=Items)
def contexts(c, q: Empty):
    return dict(
        items=[
            x
            for x in records(c.db).values()
            if c.role in ROLES[4:] or x["approval"] == "approved" and not x["deleted"]
        ]
    )


def revisions(c, id):
    rows = history(c.db, id)
    if c.role not in ROLES[4:]:
        rows = (
            [r for r in rows if r["approval"] == "approved" and not r["deleted"]]
            if rows and not rows[0]["deleted"]
            else []
        )
    check(rows, "Document unavailable")
    return rows


@tool(output=Document)
def retrieve_document(c, q: Revision):
    row = next(
        (x for x in revisions(c, q.id) if not q.revision or x["revision"] == q.revision), None
    )
    check(row, "No matching version")
    return dict(
        record=row,
        chunks=[
            r[0]
            for r in c.db.execute(
                "select body from chunks where id=? and rev=? order by seq", (q.id, row["revision"])
            )
        ],
    )


@tool(output=Items)
def compare_policy_versions(c, q: Key):
    return dict(items=revisions(c, q.id))


@tool("administrator", Document)
def save_context(c, q: Record):
    r.validate_url(q.url)
    check(not q.id or latest(c.db, q.id), "Duplicate instead of assigning a source identifier")
    return dict(record=save(c.db, q, c.actor))


@tool("administrator", Document)
def change_context(c, q: Change):
    x = latest(c.db, q.id)
    check(x and x["revision"] == q.current, "Reload before changing this revision")
    if q.action == "restore":
        src = c.db.execute(
            "select body from revisions where id=? and rev=?", (q.id, q.revision)
        ).fetchone()
        check(src, "Revision unavailable")
        x = json.loads(src[0])
        x["revision"] = q.current
    else:
        x["enabled"] = False
        if q.action == "delete":
            x["deleted"] = True
    return dict(record=save(c.db, Record.model_validate(x), c.actor, q.action))


@tool()
def extract_document(c, q: Upload):
    return dict(text=r.parse(q.name, base64.b64decode(q.data, validate=True)))


@tool("contributor")
def submit_source_proposal(c, q: r.Proposal):
    return r.submit(c.db, c.actor, q)


@tool("contributor", Items)
def proposals(c, q: Empty):
    return dict(
        items=[
            dict(dict(row), body=json.loads(row["body"]))
            for row in c.db.execute("select * from proposals order by rowid desc limit 200")
            if c.role in ROLES[3:] or row["actor"] == c.actor
        ]
    )


@tool("reviewer")
def review_proposal(c, q: Review):
    if q.action == "approved":
        c.require("administrator")
    return r.review(c.db, c.actor, q.id, q.action, q.comment)


@tool("reviewer", Items)
def audit_history(c, q: Empty):
    return dict(
        items=[dict(x) for x in c.db.execute("select * from audit order by rowid desc limit 200")]
    )


@tool("reviewer")
def validate_source(c, q: Key):
    return r.fetch_source(q.id)


@tool("administrator", Items)
def providers(c, q: Empty):
    return dict(items=p.all_providers(c.db))


@tool("administrator")
def save_provider(c, q: p.Provider):
    return dict(provider=p.install(c.db, q, c.actor))


@tool("administrator")
def test_provider(c, q: Key):
    return dict(provider=p.test(c.db, q.id))


@tool()
def health(c, q: Empty):
    reg = dataset("sources")
    return dict(
        service="running",
        version=VERSION,
        models=models.health(c.db),
        sources=len(reg),
        enabled=sum(
            x["enabled"] and not x["deleted"] and x["approval"] == "approved"
            for x in records(c.db).values()
        ),
        direct=sum(s["availability"] == "READABLE" for s in reg),
        review_due=sum(
            1
            for s in reg
            if s["last_verified"]
            and (dt.date.today() - dt.date.fromisoformat(s["last_verified"])).days
            >= s["refresh_interval"]
        ),
    )


@tool("owner")
def configure_models(c, q: Config):
    m = models.health(c.db)
    for key, val in q.model_dump().items():
        check(val == "disabled" or val in m[key], "Model unavailable")
    put(c.db, "models", q.model_dump())
    audit(c.db, c.actor, "models", "local")
    return q.model_dump()


@tool()
def openapi(c, q: Empty):
    return schema(c)


@tool(output=Items)
def search_public_products(c, q: Lookup):
    """Public USDA product snapshot. Identifiers are separate from simulated store SKUs."""
    data = dataset("products")
    rows = [
        x
        for x in data["rows"]
        if all(
            t in " ".join([x["name"], x["upc"], x["brand"]]).lower()
            for t in q.query.lower().split()
        )
    ]
    return dict(
        items=rows,
        source=data["publisher"],
        retrieved=data["retrieved_at"],
        status="CACHED VERIFIED",
    )


class Workspace(Input):
    action: Literal["list", "save", "remove"] = "list"
    id: str = Field(default="", max_length=64)
    record: Record | None = None


@tool(output=Items)
def private_workspace(c, q: Workspace):
    """Untrusted source packages, isolated per session for guests and per invitation for members."""
    import time

    from .storage import sha, uid

    key = sha(c.workspace or c.actor)
    db = c.db
    db.execute("delete from workspace where expires is not null and expires<=?", (time.time(),))
    if q.action == "save":
        check(q.record and not q.record.deleted, "Load a reference first.")
        check(
            db.execute("select count(*) from workspace where owner=?", (key,)).fetchone()[0] < 12,
            "Remove a sandbox item before adding more.",
        )
        x = q.record.model_copy(
            update=dict(id="", revision=0, approval="draft", reviewer="", verified=None)
        )
        r.validate_url(x.url)
        db.execute(
            "insert into workspace values(?,?,?,?)",
            (key, uid(), x.model_dump_json(), time.time() + 28800 if c.role == "viewer" else None),
        )
    if q.action == "remove":
        db.execute("delete from workspace where owner=? and id=?", (key, q.id))
    return dict(
        items=[
            dict(id=x[0], record=json.loads(x[1]))
            for x in db.execute(
                "select id,body from workspace where owner=? order by rowid", (key,)
            )
        ],
        temporary=c.role == "viewer",
    )


@tool(output=Items)
def search_workspace(c, q: Question):
    """Rank only the isolated collection. No global embedding generation or external access."""
    from .knowledge import words

    rows = private_workspace(c, Workspace())["items"]
    keys = set(words(q.question))

    def rank(x):
        d = x["record"]
        return sum(
            w * len(keys & set(words(d[k])))
            for w, k in [(4, "title"), (3, "keywords"), (2, "summary"), (1, "passages")]
        )

    return dict(
        items=[dict(x, score=rank(x)) for x in sorted(rows, key=rank, reverse=True) if rank(x)],
        status="Isolated sandbox",
    )


@tool(output=Items)
def semantic_search(c, q: discovery.Research):
    """Search the public reference index. Explicit consent and public terms are required for external providers."""
    return discovery.run(q)


@tool()
def search_status(c, q: Empty):
    """Read-only status of this installation's public search index."""
    return discovery.status()
