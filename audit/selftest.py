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

# Principle phrase checks catch removal or reversal of selected refinement
# clauses (ENG-DEC-015). They do not establish the complete meaning of either
# check; review remains necessary.
principles = open(os.path.join(HERE, "..", "PRINCIPLES.md"), encoding="utf-8").read()


def principle_section(text, principle_id):
    match = re.search(
        rf"^## {re.escape(principle_id)} — .*?(?=^## ENG-P-|\Z)",
        text,
        re.M | re.S,
    )
    return match.group(0) if match else ""


def principle_check(section):
    lines = section.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("**Check:**"):
            check_lines = [line]
            for continuation in lines[index + 1 :]:
                if not continuation or continuation.startswith(("**", "Refined by", "## ")):
                    break
                check_lines.append(continuation)
            return "\n".join(check_lines)
    return ""


def has_all(text, *patterns):
    return all(re.search(pattern, text, re.I | re.S) for pattern in patterns)


def p11_check_preserves_refinement(text):
    return (
        bool(text)
        and has_all(
            text,
            r"releases?.{0,150}security-related merges?.{0,150}hardware sign-offs?",
            r"(?:named human approver|human approver.{0,30}named)",
            r"other merges into `main`",
            r"required checks.{0,30}pass|passed required checks",
            r"no open question",
            r"(?:traceability|trace).{0,80}named human accountable",
        )
        and not re.search(
            r"all merges.{0,80}human approver|human approver.{0,80}all merges",
            text,
            re.I | re.S,
        )
    )


p11 = principle_section(principles, "ENG-P-11")
p11_check = principle_check(p11)
check(
    p11_check_preserves_refinement(p11_check),
    "ENG-P-11 check contains selected approval-boundary and other-merge phrases",
)


def p12_check_preserves_refinement(text):
    return bool(text) and has_all(
        text,
        r"(?:work done without an open gate|work performed when no gate is open)",
        r"(?:at least|minimum of) HIGH severity",
        r"backfill(?:ed)? honestly",
        r"CRITICAL.{0,40}(?:reserved|restricted|only).{0,80}known vulnerability.{0,80}released code",
    )


p12 = principle_section(principles, "ENG-P-12")
p12_check = principle_check(p12)
check(
    p12_check_preserves_refinement(p12_check),
    "ENG-P-12 check contains selected severity-floor and CRITICAL qualification phrases",
)
check(
    not p12_check_preserves_refinement(
        "**Check:** Work done without an open gate is recorded as a violation of at least HIGH severity and backfilled honestly. "
        "CRITICAL applies to a known vulnerability in released code, without limiting CRITICAL to that condition."
    ),
    "ENG-P-12 phrase guard rejects wording that does not reserve CRITICAL",
)
check(
    p11_check_preserves_refinement(
        principle_check(
            principle_section(
                "## ENG-P-11 — Accountability\n"
                "**Check:** Releases, security-related merges and hardware sign-offs need a named human approver. "
                "Other merges into `main` need passed required checks, no open question and traceability to a named human accountable for the line.",
                "ENG-P-11",
            )
        )
    )
    and p12_check_preserves_refinement(
        principle_check(
            "## ENG-P-12 — Pressure\n"
            "**Check:** Work performed when no gate is open must be recorded as a violation of a minimum of HIGH severity and backfilled honestly. "
            "CRITICAL is restricted to a known vulnerability affecting released code."
        )
    ),
    "principle phrase guards accept selected equivalent rewordings (vector)",
)
for omitted in (
    "Releases, security-related merges, and hardware sign-offs carry a named human approver.",
    "Other merges into `main` carry passed required checks and no open question.",
    "Other merges into `main` carry traceability to a named human accountable for the line.",
):
    check(
        not p11_check_preserves_refinement(omitted),
        "ENG-P-11 phrase guard rejects omission of an approval or evidence clause (vector)",
    )
for omitted in (
    "Work done without an open gate is recorded as a violation of at least HIGH severity.",
    "Work done without an open gate is backfilled honestly.",
    "CRITICAL is reserved for a known vulnerability in released code.",
):
    check(
        not p12_check_preserves_refinement(omitted),
        "ENG-P-12 phrase guard rejects omission of a severity or backfill clause (vector)",
    )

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
