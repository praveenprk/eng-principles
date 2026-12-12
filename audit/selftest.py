#!/usr/bin/env python3
"""selftest — offline checks of the audit itself (ENG-STD-008 §2.2).

1. The check ids in standards/ENG-STD-008 equal the ids in audit/audit.py,
   in the same order, with the same level.
2. audit/projects.json names only known kinds and known check ids.
3. render.py renders a fixture report, including a private and an
   unreadable project, and leaks no evidence for the private one.
4. CONFORMANCE.md keeps the rules its header states: statuses use the
   ENG-STD-006 §2.4 vocabulary, and every non-"not assessed" row cites
   evidence.

Usage: python3 audit/selftest.py      Exit: 0 all pass, 1 any failure.
Substrate: Python 3.11+ standard library. No network.
"""

import json
import os
import re
import subprocess
import sys
from datetime import date
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import audit  # noqa: E402
import render  # noqa: E402

failed = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        failed.append(what)


std = open(os.path.join(HERE, "..", "standards", "ENG-STD-008-contributor-readiness.md"), encoding="utf-8").read()
rows = re.findall(r"^\| `([a-z_0-9]+)` \| [^|]+\| [^|]+\| (MUST|SHOULD) \| (CRITICAL|HIGH|MEDIUM|LOW) ", std, re.M)
code = [(c[0], c[3], audit.SEVERITY[c[0]][0]) for c in audit.CHECKS]
check(rows == code, f"standard table matches audit.py: ids, levels, severities ({len(rows)} rows, {len(code)} checks)")
check(set(audit.SEVERITY) == {c[0] for c in audit.CHECKS}, "every check has a severity")
check(
    all(
        audit.SEVERITY[c][0] in ("HIGH", "CRITICAL")
        for c in ("security", "pinned", "perms", "supply", "signed", "seccons")
    ),
    "security checks are never below HIGH (ENG-DEC-013)",
)

kinds = {"rust", "python", "spec", "docs", "standards"}
ids = {c[0] for c in audit.CHECKS}
cfg = json.load(open(os.path.join(HERE, "projects.json"), encoding="utf-8"))
for p in cfg["projects"]:
    check(set(p["kinds"]) <= kinds, f"{p['name']}: kinds known")
    check(set(p.get("overrides", {})) <= ids, f"{p['name']}: overrides name known checks")
    for o in p.get("overrides", {}).values():
        check(
            o["status"] in ("pass", "fail", "n/a", "not assessed") and o["why"],
            f"{p['name']}: override has a status and a reason",
        )

# CONFORMANCE.md states its own rules in its header: the status vocabulary
# (ENG-STD-006 §2.4) and "Every non-'not assessed' row cites evidence."
conformance = open(os.path.join(HERE, "..", "CONFORMANCE.md"), encoding="utf-8").read()
VOCAB = ("conformant", "partial", "not yet", "n/a", "not assessed")


def conformance_rows(text):
    """(standard, status, evidence) cells of each ENG-STD row of a CONFORMANCE table."""
    rows = []
    for line in text.splitlines():
        if line.startswith("| ENG-STD-"):
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)][1:-1]
            rows.append((cells[0], cells[1], cells[2]) if len(cells) >= 3 else ("<row>", "malformed", "—"))
    return rows


rows = conformance_rows(conformance)
check(len(rows) >= 35, f"CONFORMANCE.md read: {len(rows)} ENG-STD rows, five projects x seven standards")
standards = tuple(f"ENG-STD-{number:03}" for number in range(1, 8))
check(
    all(sum(row[0].split(" ", 1)[0] == standard for row in rows) == 5 for standard in standards),
    "every ENG-STD-001 through ENG-STD-007 has exactly five CONFORMANCE.md rows",
)
check(
    all(s in VOCAB for _, s, _ in rows),
    "every CONFORMANCE.md status uses the ENG-STD-006 §2.4 vocabulary",
)
check(
    all(e and e != "—" for _, s, e in rows if s != "not assessed"),
    "every non-'not assessed' CONFORMANCE.md row cites evidence",
)
bad = conformance_rows("| ENG-STD-001 X | compliant | — |\n| ENG-STD-002 Y | not yet | — |\n")
check(not all(s in VOCAB for _, s, _ in bad), "a status outside the vocabulary is caught (vector)")
check(
    not all(e and e != "—" for _, s, e in bad if s != "not assessed"),
    "a row that cites no evidence is caught (vector)",
)
bad_coverage = conformance_rows(
    "".join(f"| {standard} Coverage | not assessed | — |\n" for _ in range(5) for standard in standards).replace(
        "ENG-STD-007 Coverage | not assessed | — |\n", "ENG-STD-001 Coverage | not assessed | — |\n", 1
    )
)
check(
    not all(sum(row[0].split(" ", 1)[0] == standard for row in bad_coverage) == 5 for standard in standards),
    "duplicate standard row and omitted standard are caught (vector)",
)
bad_coverage[0] = ("<row>", "malformed", "—")
check(
    not all(sum(row[0].split(" ", 1)[0] == standard for row in bad_coverage) == 5 for standard in standards),
    "a malformed row cannot conceal a missing standard (vector)",
)


# ENG-STD-006 §2.2: resolved violations retain their date and commit.
def resolved_statuses(text):
    entries = re.split(r"^### ENG-V-\d{3}\s*$", text, flags=re.M)[1:]
    return re.findall(
        r"^\s*\*{0,2}Status\*{0,2}\s*:\s*(RESOLVED[^\n]*)$",
        "\n".join(entries),
        re.M | re.I,
    )


def valid_resolved_status(status):
    date_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", status)
    if date_match is None:
        return False
    try:
        date.fromisoformat(date_match.group(1))
    except ValueError:
        return False
    revision = status[date_match.end() :].strip(" \t,;—-")
    if re.fullmatch(r"PR #\d+", revision, re.I):
        return True
    commit_match = re.fullmatch(r"([0-9a-fA-F]{7,40})(?:\s*\([^)]*\))?", revision)
    if commit_match is None:
        return False
    return (
        subprocess.run(
            ["git", "cat-file", "-e", f"{commit_match.group(1)}^{{commit}}"],
            cwd=os.path.join(HERE, ".."),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        ).returncode
        == 0
    )


violations = open(os.path.join(HERE, "..", "VIOLATIONS.md"), encoding="utf-8").read()
violation_headings = re.findall(r"^### (ENG-V-\d{3})\s*$", violations, flags=re.M)
violation_entries = re.split(r"^### ENG-V-\d{3}\s*$", violations, flags=re.M)[1:]


def unique_violation_ids(text):
    identifiers = re.findall(r"^### (ENG-V-\d{3})\s*$", text, flags=re.M)
    return len(identifiers) == len(set(identifiers))


def valid_violation_entry(entry):
    fields = ("Rule says", "Repo did", "Severity", "Impact", "Fix", "When", "Status", "Anchor")
    values = {
        field: re.search(
            rf"^\s*{re.escape(field)}\s*:\s*(.*(?:\n(?!\s*(?:{'|'.join(map(re.escape, fields))})\s*:).*)*)",
            entry,
            re.M,
        )
        for field in fields
    }
    if not all(match is not None and match.group(1).strip() for match in values.values()):
        return False
    severity = " ".join(values["Severity"].group(1).split())
    return (
        re.fullmatch(
            r"(?:CRITICAL|HIGH|MEDIUM|LOW)\s+—\s*ENG-STD-006 §2\.3 [a-z]:\s*\S.*",
            severity,
            re.I,
        )
        is not None
    )


VIOLATION_SEVERITIES = {"CRITICAL", "HIGH", "MEDIUM", "LOW"}


def violation_severities(text):
    entries = re.split(r"^### ENG-V-\d{3}\s*$", text, flags=re.M)[1:]
    return re.findall(r"^\s*Severity\s*:\s*(\S+)", "\n".join(entries), re.M | re.I)


check(bool(violation_entries), "VIOLATIONS.md has entries to validate")
check(
    len(violation_headings) == len(violation_entries) and unique_violation_ids(violations),
    "every violation heading has a unique ENG-V-NNN identifier (ENG-STD-001 §2.1)",
)
check(
    all(valid_violation_entry(entry) for entry in violation_entries),
    f"every violation entry has non-empty required register fields ({len(violation_entries)} entries)",
)
severities = violation_severities(violations)
check(
    bool(severities) and all(severity in VIOLATION_SEVERITIES for severity in severities),
    "every violation severity uses the ENG-STD-006 §2.3 vocabulary",
)
urgent_severity = "### ENG-V-999\nSeverity: URGENT — ENG-STD-006 §2.3 c: source\n"
check(
    not all(severity in VIOLATION_SEVERITIES for severity in violation_severities(urgent_severity)),
    "an unrecognized violation severity is rejected (vector)",
)


def violation_statuses(text):
    entries = re.split(r"^### ENG-V-\d{3}\s*$", text, flags=re.M)[1:]
    return re.findall(r"^\s*Status\s*:\s*(\S+)", "\n".join(entries), re.M | re.I)


VIOLATION_STATUSES = {"OPEN", "PARTIALLY_RESOLVED", "RESOLVED"}
statuses = violation_statuses(violations)
check(
    bool(statuses) and all(status.upper() in VIOLATION_STATUSES for status in statuses),
    "every violation status uses the ENG-STD-006 §2.4 vocabulary",
)
closed_status = "### ENG-V-999\nStatus: CLOSED\n"
check(
    not all(status.upper() in VIOLATION_STATUSES for status in violation_statuses(closed_status)),
    "an unrecognized violation status is rejected (vector)",
)

duplicate_violation_ids = "### ENG-V-001\nEntry one\n### ENG-V-001\nEntry two\n"
check(
    not unique_violation_ids(duplicate_violation_ids),
    "duplicate violation identifiers are rejected (vector)",
)
missing_field_entry = (
    "Rule says: rule\nRepo did: action\nSeverity: MEDIUM\nImpact: impact\nFix: fix\nWhen: now\nStatus: OPEN\n"
)
check(
    not valid_violation_entry(missing_field_entry),
    "a violation entry missing a required field is caught (vector)",
)
check(
    not valid_violation_entry(
        "Rule says: rule\nRepo did: action\n"
        "Severity: MEDIUM — no grading-rule citation\nImpact: impact\nFix: fix\n"
        "When: now\nStatus: OPEN\nAnchor: anchor\n"
    ),
    "a violation severity missing its grading-rule citation is caught (vector)",
)
check(
    not valid_violation_entry(
        "Rule says: rule\nRepo did: action\n"
        "Severity: URGENT — ENG-STD-006 §2.3 c: source\nImpact: impact\n"
        "Fix: fix\nWhen: now\nStatus: OPEN\nAnchor: anchor\n"
    ),
    "an unknown violation severity is caught (vector)",
)
resolved = resolved_statuses(violations)
check(bool(resolved), "VIOLATIONS.md has resolved entries to validate")
check(
    all(valid_resolved_status(status) for status in resolved),
    "every resolved violation status records a date and commit (ENG-STD-006 §2.2)",
)
missing_revision = "RESOLVED — 2026-12-11"
check(
    not valid_resolved_status(missing_revision),
    "a resolved violation status without a revision after its date is caught (vector)",
)
check(
    not valid_resolved_status("RESOLVED — 2026-02-30, 030ed11"),
    "a resolved violation status with an impossible date is caught (vector)",
)
check(
    not valid_resolved_status("RESOLVED — 2026-02-28, see the wiki"),
    "a resolved violation status with arbitrary text instead of a revision is caught (vector)",
)
check(
    not valid_resolved_status("RESOLVED — 2026-02-28, 0000000"),
    "a resolved violation status with a nonexistent commit is caught (vector)",
)
check(
    valid_resolved_status("RESOLVED — 2026-02-28, PR #16"),
    "a resolved violation status with a valid ISO date and revision is accepted (vector)",
)
check(
    valid_resolved_status("RESOLVED — 2026-02-28, 030ed11 (PR #16)"),
    "a resolved violation status with an existing commit and PR reference is accepted (vector)",
)
check(
    not valid_resolved_status("RESOLVED — 2026-11-22, —"),
    "a resolved violation status with no revision after its date is caught (vector)",
)
check(
    resolved_statuses("### ENG-V-999\n  status  : RESOLVED — 2026-11-22, 030ed11\n")
    == ["RESOLVED — 2026-11-22, 030ed11"],
    "a resolved status with alternate spacing and capitalization is found (vector)",
)


def maturity_rows(text):
    """Cells of each data row in the Maturity table."""
    section = text.split("## Maturity (ENG-STD-009)", 1)[-1].split("\n## ", 1)[0]
    rows = []
    for line in section.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
            if cells and cells[0] != "Deliverable" and not set("".join(cells)) <= {"-", ":"}:
                rows.append(cells)
    return rows


def valid_maturity_rows(rows):
    def valid_date(value):
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
            return False
        try:
            date.fromisoformat(value)
        except ValueError:
            return False
        return True

    return all(
        len(row) == 6 and all(row) and row[2] in {f"L{level}" for level in range(7)} and valid_date(row[3])
        for row in rows
    )


maturity = maturity_rows(conformance)
check(
    bool(maturity) and valid_maturity_rows(maturity),
    "every Maturity row has six non-empty fields, an L0-L6 level, and a valid ISO date",
)


def maturity_fixture(level="L1", read="2026-12-10", evidence="evidence", blocker="blocked"):
    return maturity_rows(
        "| Deliverable | Kind | Level | Read | Evidence (commit) | Blocks the next level |\n"
        "|-------------|------|-------|------|-------------------|-----------------------|\n"
        f"| fixture | software | {level} | {read} | {evidence} | {blocker} |\n"
    )


check(not valid_maturity_rows(maturity_fixture(evidence="")), "an empty maturity evidence cell is caught (vector)")
check(not valid_maturity_rows(maturity_fixture(read="2026-02-30")), "an invalid ISO calendar date is caught (vector)")
check(not valid_maturity_rows(maturity_fixture(blocker="")), "an empty maturity blocker is caught (vector)")

secret = "SECRET-EVIDENCE-TEXT"


def mk(st, ev):
    return {
        "id": "readme",
        "group": "Front door",
        "title": "README",
        "level": "MUST",
        "ref": "x",
        "severity": "HIGH",
        "severity_basis": "x",
        "status": st,
        "evidence": ev,
    }


fixture = {
    "generated": "2026-01-01T00:00Z",
    "projects": [
        {
            "name": "pub",
            "url": "https://example.invalid/pub",
            "kinds": ["rust"],
            "private": False,
            "readable": True,
            "head": "abc1234",
            "gaps": {"HIGH": 1},
            "must": [1, 2],
            "should": [0, 0],
            "checks": [mk("pass", "README.md"), mk("fail", "no LICENSE")],
        },
        {
            "name": "priv",
            "url": "https://example.invalid/priv",
            "kinds": ["python"],
            "private": True,
            "readable": True,
            "head": "def5678",
            "must": [0, 1],
            "should": [0, 0],
            "checks": [mk("fail", secret)],
        },
        {
            "name": "gone",
            "url": "https://example.invalid/gone",
            "kinds": ["docs"],
            "private": False,
            "readable": False,
            "head": "",
            "must": [0, 0],
            "should": [0, 0],
            "checks": [mk("not assessed", "repository not readable with this token")],
        },
    ],
}
html = render.page(fixture)
check(html.startswith("<!doctype html>") and "</html>" in html, "render produces a whole page")
check(secret not in html, "private project's evidence not rendered")
pub = json.dumps(render.public(fixture))
check(secret not in pub and "def5678" not in pub, "published report.json carries no private evidence or HEAD")
check(
    '"priv"' not in pub and '"gone"' not in pub,
    "published report.json leaves private and unreadable repositories out entirely",
)
check("README.md" in pub, "public project's evidence kept in the published report")
unreadable = {
    "projects": [
        {
            "name": "u",
            "private": False,
            "readable": False,
            "head": "0a1b2c3",
            "checks": [mk("not assessed", "LEAK-IF-SHOWN")],
        }
    ]
}
pub_u = json.dumps(render.public(unreadable))
check("LEAK-IF-SHOWN" not in pub_u and "0a1b2c3" not in pub_u, "an unreadable repository is redacted as private")
check(render.public(unreadable)["projects"] == [], "an unreadable repository is left out of the published report")
check("not assessed" in html, "unreadable project shown as not assessed")
check('class="sev HIGH"' in html, "failing check shows its severity")

# fmt_lint detects languages from the repository, whatever its kinds
# (ENG-STD-004 §0, ENG-DEC-015): extension, shebang under hooks/ or scripts/,
# and inline <script> in HTML.
files = {
    "hooks/commit-msg": "#!/bin/sh\n",
    "scripts/ci/check": "#!/usr/bin/env python3\n",
    "index.html": "<p>x</p><script>let a = 1</script>",
    "page.html": '<script src="x.js"></script>',
    "README.md": "",
    "src/lib.rs": "",
}
found = audit.languages(list(files), lambda p: files[p])
check(
    set(found) == {"Shell", "Python", "JavaScript/TypeScript", "Rust"},
    f"fmt_lint detects languages by extension, shebang and inline script ({sorted(found)})",
)
check(
    found["JavaScript/TypeScript"] == "index.html (inline <script>)",
    "an external <script src> alone is not inline code",
)
check(audit.languages(["README.md", "docs/a.md"], lambda p: "") == {}, "no executable text: fmt_lint is n/a")

# The shared commit check is called pinned to a full commit SHA (ENG-DEC-009).
pin = "uses: praveenprk/eng-principles/.github/workflows/commit-check.yml@"
check(
    audit.shared_check_ref([pin + "f972b72d677281e33373ed6e3368027ec443a4d0\n"]) == "pinned", "a 40-hex SHA is pinned"
)
check(audit.shared_check_ref([pin + "main\n"]) == "unpinned", "a branch is not pinned")
check(audit.shared_check_ref([pin + "f972b72\n"]) == "unpinned", "a short SHA is not pinned")
check(audit.shared_check_ref(["name: ci\n"]) is None, "no call: not called")
check(
    audit.shared_check_ref(["#       uses: " + pin.split("uses: ")[-1] + "<sha>\n"]) is None,
    "a usage example in a comment is not a call",
)
local = "    uses: ./.github/workflows/commit-check.yml\n"
check(audit.shared_check_ref([local], home=True) == "pinned", "eng-principles calling its own check locally: pinned")
check(audit.shared_check_ref([local]) is None, "another repository's local copy is not the shared check")

# ci_green preserves the check-runs path and falls back to Actions and commit
# statuses only when that endpoint is unreadable.
repo = SimpleNamespace(full="owner/repo", default="main")
original_gh = audit.gh
audit.gh = lambda path: None
unreadable_ci = audit.c_ci_green(repo, {})
check(
    unreadable_ci == {"status": "not assessed", "evidence": "needs Actions: read and Commit statuses: read"},
    "ci_green is not assessed when all three endpoints are unreadable",
)
audit.gh = lambda path: {"check_runs": []}
empty_ci = audit.c_ci_green(repo, {})
check(empty_ci["status"] == "fail", "ci_green fails when readable check-runs response is empty")


def fallback_gh(responses):
    return lambda path: next(
        (
            value
            for prefix, value in sorted(responses, key=lambda item: len(item[0]), reverse=True)
            if path.startswith(prefix)
        ),
        None,
    )


head_path = "repos/owner/repo/commits/main"
actions_path = "repos/owner/repo/actions/runs?"
status_path = "repos/owner/repo/commits/main/status"
audit.gh = fallback_gh(
    [
        ("repos/owner/repo/commits/main/check-runs?", None),
        (head_path, {"sha": "abc123"}),
        (
            actions_path,
            {
                "workflow_runs": [
                    {"status": "completed", "conclusion": "success", "name": "CI"},
                    {"status": "in_progress", "conclusion": None, "name": "Still running"},
                ]
            },
        ),
        (status_path, {"state": "pending", "statuses": [], "total_count": 0}),
    ]
)
actions_green = audit.c_ci_green(repo, {})
check(
    actions_green["status"] == "pass" and "1 workflow runs" in actions_green["evidence"],
    "ci_green passes on completed green Actions runs and empty pending combined status",
)

audit.gh = fallback_gh(
    [
        ("repos/owner/repo/commits/main/check-runs?", None),
        (head_path, {"sha": "abc123"}),
        (
            actions_path,
            {
                "workflow_runs": [
                    {"status": "completed", "conclusion": "failure", "name": "Build"},
                    {"status": "completed", "conclusion": "success", "name": "Tests"},
                ]
            },
        ),
        (status_path, None),
    ]
)
actions_red = audit.c_ci_green(repo, {})
check(
    actions_red["status"] == "fail" and "Build" in actions_red["evidence"], "ci_green names failing Actions workflows"
)

audit.gh = fallback_gh(
    [
        ("repos/owner/repo/commits/main/check-runs?", None),
        (head_path, {"sha": "abc123"}),
        (actions_path, None),
        (status_path, {"state": "failure", "statuses": [{"context": "lint", "state": "failure"}]}),
    ]
)
status_red = audit.c_ci_green(repo, {})
check(
    status_red["status"] == "fail" and "lint" in status_red["evidence"], "ci_green names failing commit status contexts"
)

audit.gh = fallback_gh(
    [
        ("repos/owner/repo/commits/main/check-runs?", None),
        (head_path, {"sha": "abc123"}),
        (actions_path, None),
        (status_path, {"state": "pending", "statuses": [{"context": "deploy", "state": "pending"}]}),
    ]
)
pending_status_unreadable_actions = audit.c_ci_green(repo, {})
check(
    pending_status_unreadable_actions["status"] in ("fail", "not assessed")
    and "pending" in pending_status_unreadable_actions["evidence"]
    and "Actions" not in pending_status_unreadable_actions["evidence"],
    "ci_green rejects pending statuses and identifies only the readable source",
)

audit.gh = fallback_gh(
    [
        ("repos/owner/repo/commits/main/check-runs?", None),
        (head_path, {"sha": "abc123"}),
        (actions_path, None),
        (status_path, {"state": "pending", "statuses": [], "total_count": 0}),
    ]
)
pending_aggregate = audit.c_ci_green(repo, {})
check(
    pending_aggregate["status"] == "not assessed" and "needs Actions: read" in pending_aggregate["evidence"],
    "ci_green does not treat an empty pending aggregate as evidence when Actions are unreadable",
)

audit.gh = fallback_gh(
    [
        ("repos/owner/repo/commits/main/check-runs?", None),
        (head_path, {"sha": "abc123"}),
        (actions_path, {"workflow_runs": []}),
        (status_path, {"state": "success", "statuses": [{"context": "build", "state": "success"}]}),
    ]
)
status_green = audit.c_ci_green(repo, {})
check(
    status_green["status"] == "pass"
    and "Commit statuses" in status_green["evidence"]
    and "0 workflow runs" in status_green["evidence"]
    and "1 commit statuses" in status_green["evidence"],
    "ci_green passes when commit statuses exist and none failed",
)

audit.gh = fallback_gh(
    [
        ("repos/owner/repo/commits/main/check-runs?", None),
        (head_path, {"sha": "abc123"}),
        (actions_path, {"workflow_runs": []}),
        (status_path, {"state": "success", "statuses": []}),
    ]
)
no_verification = audit.c_ci_green(repo, {})
check(
    no_verification["status"] == "fail" and "nothing verifies main" in no_verification["evidence"],
    "ci_green fails when neither fallback has verification",
)

audit.gh = fallback_gh(
    [
        ("repos/owner/repo/commits/main/check-runs?", None),
        (head_path, {"sha": "abc123"}),
        (actions_path, {"workflow_runs": [{"status": "completed", "conclusion": "success", "name": "CI"}]}),
        (status_path, {"statuses": [{"context": "deploy", "state": "failure"}]}),
    ]
)
combined_red = audit.c_ci_green(repo, {})
check(
    combined_red["status"] == "fail" and "deploy" in combined_red["evidence"],
    "ci_green fails on failing commit statuses even when Actions are green",
)

audit.gh = fallback_gh(
    [
        ("repos/owner/repo/commits/main/check-runs?", None),
        (head_path, {"sha": "abc123"}),
        (actions_path, {"workflow_runs": [{"status": "completed", "conclusion": "success", "name": "CI"}]}),
        (status_path, {"state": "pending", "statuses": [{"context": "deploy", "state": "pending"}]}),
    ]
)
combined_pending = audit.c_ci_green(repo, {})
check(
    combined_pending["status"] in ("fail", "not assessed")
    and "pending" in combined_pending["evidence"]
    and "Actions" in combined_pending["evidence"]
    and "Commit statuses" in combined_pending["evidence"],
    "ci_green rejects pending statuses when Actions runs are green",
)

audit.gh = fallback_gh(
    [
        ("repos/owner/repo/commits/main/check-runs?", None),
        (head_path, {"sha": "abc123"}),
        (actions_path, None),
        (status_path, {"statuses": []}),
    ]
)
actions_unreadable = audit.c_ci_green(repo, {})
check(
    actions_unreadable["status"] == "not assessed" and "needs Actions: read" in actions_unreadable["evidence"],
    "ci_green is not assessed when Actions is unreadable and statuses are empty",
)
audit.gh = original_gh

# ADP's register ruling is specific to that repository and requires both paths.
adp = SimpleNamespace(
    full="praveenprk/agent-dispatch-protocol",
    has=lambda *patterns: {
        r"DEFECTS\.md": "DEFECTS.md",
        r"proposals/.+": "proposals/ADP-0.md",
    }.get(patterns[0]),
)
adp_registers = audit.c_registers(adp, {})
check(
    adp_registers
    == {
        "status": "pass",
        "evidence": "DEFECTS.md and proposals/ (ADP-0 §4, §5) are ADP's registers; governor ruling 2026-12-09",
    },
    "ADP registers pass on the governor's ruling when both paths exist",
)
adp_missing = SimpleNamespace(
    full=adp.full, has=lambda *patterns: None if patterns[0] == r"proposals/.+" else "DEFECTS.md"
)
check(audit.c_registers(adp_missing, {})["status"] == "fail", "ADP registers fail if proposals/ is absent")
generic = SimpleNamespace(
    full="owner/other",
    paths=["DECISIONS.md", "VIOLATIONS.md", "CONFORMANCE.md"],
    has=lambda *patterns: next(
        (
            p
            for p in ("DECISIONS.md", "VIOLATIONS.md", "CONFORMANCE.md")
            if any(re.fullmatch(pat, p, re.I) for pat in patterns)
        ),
        None,
    ),
)
check(audit.c_registers(generic, {})["status"] == "pass", "other repositories retain the generic register check")

sys.exit(1 if failed else 0)
