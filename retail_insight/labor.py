"""Triage uses descriptions of events, without requiring legal keywords."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Pathway:
    label: str
    pattern: str
    sources: str
    step: str
    ask: str
    draft: str


PATHS = [
    Pathway(
        "Exit obstruction",
        r"exit|escape route|fire door|blocked (door|aisle)",
        "S04 S06 S01 C06",
        "Move clear, warn others from safety and alert the person responsible for the floor immediately. In an emergency use a safe route and call 911 in the US.",
        "Which door is affected and is anyone trapped or in danger now?",
        "Please clear the obstructed exit at [location] immediately, check the other routes and confirm when safe access is restored.",
    ),
    Pathway(
        "Equipment hazard",
        r"baler|compactor|crusher|conveyor|pallet jack|cardboard press|cardboard machine|safety gate|machine guard|missing guard|broken guard|sensor|interlock|forklift|machin|jammed|lockout|unsafe equipment",
        "S02 S03 S06 S01",
        "Stay clear. Do not use, bypass, test or service the equipment. Alert a supervisor now and request trained maintenance and a safe alternate assignment. For immediate danger move to safety and call 911 in the US.",
        "Which unit and location? Has anyone been injured or is anyone at immediate risk?",
        "Please take [equipment] out of use pending a qualified safety check. I observed [fault] at [time]. Please confirm the response and a safe alternative task.",
    ),
    Pathway(
        "Possible retaliation",
        r"retaliat|punish|after i (spoke|told|report|complain|rais)|report.*(now|then|later|chang|cut|fired)|complain.*(shift|cut|hours|fired|terminated|then|later|suspend)|whistleblow",
        "S07 S06 W02",
        "Write down the original report first, then the later change, dates, people aware and any explanation. Timing alone does not establish retaliation. Check applicable deadlines promptly.",
        "What did you report, when and to whom? What exactly changed and what reason was given?",
        "On [date] I reported [concern] to [recipient]. On [date] I noticed [change]. Please explain the reason in writing, preserve both records and arrange a review.",
    ),
    Pathway(
        "Family caregiving",
        r"\b(?:(?:grand|step)?(?:mother|father|mom|dad)|mum|grandma|grandpa|parent|daughter|son|spouse|wife|husband|family|my (?:child|sister|brother|partner))\b|caregiv|care for",
        "F01 F05 F04 F19 W04 W11",
        "I’m sorry you’re dealing with this. Report a missed shift promptly through your usual channel and keep the confirmation. Separately, ask the leave team how to request family care leave.",
        "Which shift do you need off?",
        "I need time off for family care. Please explain the reporting and leave steps.",
    ),
    Pathway(
        "Accessible communication",
        r"accommodat|disabil|in writing|written (instructions|explanation)|deaf|hear(ing)? (loss|impaired)|medical condition|can.t (hear|stand|read)|accessible|interpreter|caption",
        "F07 F06 C05 C02",
        "Explain what makes the process difficult and what change would help. You can start in plain language and ask for a written response. Use a private channel for any required documentation.",
        "What format or adjustment would let you participate? Is there a deadline or meeting coming up?",
        "Because of a medical condition I need [adjustment, such as written instructions] to participate in [process]. Please provide the steps and deadlines in writing and let me know who can discuss alternatives.",
    ),
    Pathway(
        "Collective activity",
        r"discuss.*(pay|wage)|wage.*discuss|talk.*(pay|salar|wage)|coworker.*(earn|pay|wage|together)|organiz|collective|petition|unioniz",
        "F17 F11 F12 C04",
        "Covered employees generally may discuss their pay together. If someone tells you to stop, record the exact direction, time and setting. Contact the NLRB with questions about coverage.",
        "Are you acting with coworkers about working conditions? Are you a supervisor, and what rule or restriction was stated?",
        "Please clarify in writing the rule being applied to our discussion of pay and provide the policy and review contact.",
    ),
    Pathway(
        "Attendance and PPTO",
        r"ppto|protected paid|point|attendance|occurrence|late (in|to)|tardy|no call|no.show",
        "W10 W04 W11 W02",
        "I can’t confirm that a point will be removed. Compare the missed minutes, available balance, entry date, absence report and schedule. Ask for the current rule and a written review.",
        "Which shift and location, how many minutes were missed and covered, and what does the receipt show?",
        "Please review the attendance entry for [shift]. I requested [time] of PPTO on [date]. Please confirm the current rule, time applied and correction or appeal steps.",
    ),
    Pathway(
        "Medical or intermittent leave",
        r"\bleave\b|fmla|sedgwick|intermittent|surgery|hospital|ongoing treatment|flare.up|doctor|treatment",
        "F01 F19 F05 F04 W11",
        "Report any missed shift promptly. Ask the leave administrator about eligibility, certifications, deadlines and how to record each intermittent absence. Keep each confirmation.",
        "Is this for you or a relative, once or recurring? What are the dates, worksite, length of service and hours worked?",
        "Please explain the leave process for [dates/frequency], including notice, intermittent absences, certification deadlines and who can help with my case.",
    ),
    Pathway(
        "Unpaid work",
        r"off.{1,5}clock|clock(ed)? out|before (my )?shift|after (my )?shift|work.*(break|unpaid)|unpaid (work|training)|punch(ed|ing)? out|clock(ing)? out|before (punch|clock)(ing)? in",
        "F15 F14 C01 T07",
        "Reconstruct the actual minutes and tasks. Keep your own time records and ask payroll for a correction and receipt.",
        "Who directed or knew of the work, when was it done and what was recorded?",
        "Please review work performed from [time] to [time] on [date], correct my time record and confirm when it will be paid.",
    ),
    Pathway(
        "Overtime",
        r"over.?time|time and a half|over (40|forty)|4[1-9] hours|50 hours",
        "F14 F15 C01 T07",
        "Total actual work hours by workweek and compare with your pay statement. Check classification, regular rate and local law.",
        "Which workweek, hours, rate and classification does payroll show?",
        "Please explain the overtime calculation for [week], including hours, classification and regular rate, and correct any discrepancy.",
    ),
    Pathway(
        "Wage discrepancy",
        r"wages?|paycheck|shorted|short pay|pay ?stub|payroll|missing (hours|pay)|underpaid|not paid|final pay|owed|deduct",
        "T07 T02 F15 C01 T01",
        "Compare timecards, wage agreement and pay statement. Record each amount and due date. Contact payroll and check the agency filing deadline promptly.",
        "Where did you work, what was due, when and what did you receive?",
        "Please reconcile my pay for [period]. My records show [amount/hours] and the statement shows [difference]. Please explain and correct any error.",
    ),
    Pathway(
        "Harassment or discrimination",
        r"harass|discrimin|slur|racial|unwanted|hostile|touch(ed|ing)|racist|sexist|bully|sexual|unequal|pregnan",
        "F18 F09 F10 T03 W02 F08",
        "Prioritize safety. Record words and conduct separately from your interpretation. Choose a reporting route away from anyone involved. Check agency deadlines even during internal review.",
        "Are you safe? When and where did it happen, who witnessed it and is there a possible protected basis?",
        "I am reporting [specific conduct] on [dates]. Please arrange a private review, explain safeguards against retaliation and confirm next steps and a contact.",
    ),
    Pathway(
        "Workplace safety",
        r"safety|hazard|unsafe|chemical|spill|injur|training|safety data",
        "S06 S01 S05 C03",
        "Move away from the hazard. Alert the responsible lead and ask for a trained response. In an emergency get to safety and call 911 in the US.",
        "What is the immediate risk and where? Has anyone been exposed or injured?",
        "Please address [hazard] at [location], arrange a trained response and confirm safe work instructions before the task resumes.",
    ),
    Pathway(
        "Unemployment",
        r"unemployment|laid off|jobless|lost my job",
        "T06 W02",
        "Check your state unemployment agency promptly. Collect employment dates, earnings, separation notice and the stated reason. Only the agency can decide benefits.",
        "Which state did you work in? When was your last shift and did you receive a determination?",
        "Please provide my dates of employment, last day worked and the recorded reason for separation in writing.",
    ),
    Pathway(
        "Discipline and appeals",
        r"disciplin|coach(ed|ing)|write.?up|written up|suspend|suspension|terminat|fired|appeal|investigat|representation|union rep|interview",
        "F13 W02 T06 F11",
        "Ask whether this is an investigation or a decision. Request the written reason, evidence, policy version and appeal deadline. If union represented, ask about representation before investigatory questioning.",
        "Is a meeting scheduled? Is there union representation, a written decision or a deadline?",
        "I request review of [decision/date]. Please provide the reasons, policy version, evidence, review procedure and deadline, and confirm receipt.",
    ),
    Pathway(
        "Schedule",
        r"schedul|shift|availability|hours (cut|changed)|rota",
        "W12 W02",
        "Keep both schedule versions and change timestamps. Ask for the effective shift, reason and process for resolving conflicts. Check rules for your location.",
        "What was the old shift, when were you notified and what change do you need?",
        "Please confirm my shift for [date], the reason for the change and whether [alternative] can be arranged.",
    ),
    Pathway(
        "PTO",
        r"\bpto\b|paid time|vacation|holiday",
        "W11 W10 W04",
        "Check your available hours and the current request and approval process. Confirm the absence-reporting step separately.",
        "Which date, type of paid time and balance are shown?",
        "Please explain how to request paid time for [date], when a decision is expected and which separate reporting steps apply.",
    ),
    Pathway(
        "Report an absence",
        r"absence|call (out|in)|(?:tomorrow|today|monday|tuesday|wednesday|thursday|friday|saturday|sunday) off|miss (my |a )?shift|sick|can.t come|day off",
        "W04 F05 W11",
        "Use the usual absence reporting channel promptly and save your confirmation. Ask separately about pay, leave and attendance.",
        "When is your shift? Have you received a confirmation and do you expect more missed shifts?",
        "I need to report an absence for [shift]. Please confirm the correct channel, what else I need to do and how to request leave assistance.",
    ),
    Pathway(
        "Management and ethics",
        r"ethics|manager|supervisor|open door|management|hr\b|help me|report a concern|complaint|nobody.*help",
        "W02 W04 W01",
        "Ask for a named contact, a response date and a written receipt. If someone involved is your usual contact, choose another available channel.",
        "What outcome would help, and whom have you already contacted?",
        "I need assistance with [issue]. Please identify the appropriate contact, steps and deadline and confirm receipt in writing.",
    ),
    Pathway(
        "Employment records",
        r"journal|records?|timeline|document|chronology|evidence",
        "W02",
        "Organize a timeline by event date. Keep original files unchanged where authorized. Separate exact words, observations and interpretations. Use the encrypted journal if helpful.",
        "Which dates, receipts, people, case numbers or follow-ups are missing?",
        "Please provide copies of my [records] for [dates], or the process and contact for requesting them.",
    ),
]
GENERAL = Pathway(
    "Find the right contact",
    "",
    "",
    "Start with the next deadline and what you need in writing. No verified process was identified yet.",
    "What happened, where do you work, and is there an immediate safety issue or deadline?",
    "I need help with [issue]. Please tell me who can assist and what steps or deadlines apply.",
)


def match(question):
    q = question.lower()
    hits = [p for p in PATHS if re.search(p.pattern, q)]
    if (
        hits
        and hits[0].label == "Possible retaliation"
        and not re.search("safe|hazard|injur|whistle", q)
    ):
        from dataclasses import replace

        hits[0] = replace(
            hits[0],
            sources="F08 F10 W02" if re.search("harass|discrim|accommodat|eeo", q) else "W02 F12",
        )
    return hits
