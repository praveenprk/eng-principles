# PRINCIPLES.md
# Engineering — Core Principles
# Status: Append only. A principle may be refined. Its bar may never be lowered, and it may never be removed (CHARTER: The bar).

Each principle has a statement, a reason, and a **check**: how anyone can
tell whether it is being followed. A principle without a check is a wish.

IDs are never renumbered. ENG-P-13 was added after ENG-P-01..12, but it is
the software ground the others rest on, so it is listed first. The ground of
the whole practice is physical reality and evidence (CHARTER, ENG-DEC-016).

---

## ENG-P-13 — Unix discipline (the software ground)
Build small tools that do one thing, speak plain text, compose through
pipes, stay quiet on success, fail loudly, and run on the smallest substrate
they can.
**Why:** Small composable parts outlive frameworks, vendors, and paradigms.
Plain text outlives every file format. A tool that runs on a coffee machine
also runs on a space station.
**Check:** ENG-STD-003 §0. Each tool states its purpose in one sentence, its
I/O contract, its exit codes, and its minimum substrate, and all four hold.

---

## ENG-P-01 — Intent before artifact
Write down the problem and the contract before building the thing.
**Why:** Code, boards, and enclosures are expensive to change once they exist. Written intent is cheap to change.
**Check:** Every non-trivial artifact traces to a written requirement (RFC/SPEC or equivalent). See ENG-STD-002.

## ENG-P-02 — Every rule is falsifiable
A requirement that cannot fail a test or an inspection is not a requirement.
**Why:** Untestable rules turn into opinion, and opinion gives way under pressure.
**Check:** Each MUST/MUST NOT has at least one test, inspection, or measurement bound to it.

## ENG-P-03 — Every change is traceable
Every change carries a reason that resolves to a governed entry.
**Why:** Without a recorded reason, history is just a sequence of diffs, and no one can tell why anything changed.
**Check:** Commit and revision messages carry an anchor that resolves. See ENG-STD-005.

## ENG-P-04 — Enforce mechanically
A rule that a machine can check is checked by a machine (hook, CI, linter, DRC/ERC).
**Why:** Willpower erodes. A rule kept in a hook keeps holding when attention lapses.
**Check:** Each standard lists which of its clauses are machine-enforced and which are reviewed.

## ENG-P-05 — History is append-only
Decisions, violations, and principles are superseded, never deleted.
**Why:** Rewriting history destroys the evidence needed to understand present state.
**Check:** Registers contain no deletions. Superseded entries point forward.

## ENG-P-06 — Honest state
Known gaps are recorded (VIOLATIONS register, xfail tests, ICS `not yet`). A
conformance claim needs evidence.
**Why:** A system that hides its defects cannot be trusted about anything else.
**Check:** No `conformant` mark without a test or commit reference.

## ENG-P-07 — Interfaces are contracts
Every module, service, board, and connector publishes what it **accepts**,
what it **guarantees**, and what it **refuses**.
**Why:** Sharp interfaces let parts change on either side without the change spreading.
**Check:** Public interfaces have a contract section. Refusals are explicit, not undefined behaviour.

## ENG-P-08 — Fail closed
When a check cannot complete, the system refuses rather than proceeds.
**Why:** A failure that leaks is worse than a failure that halts.
**Check:** Error paths are tested. Default states (software flags, hardware pull-ups/resets) are the safe state.

## ENG-P-09 — Fewest moving parts
Add no dependency, component, abstraction, or process without a stated reason.
**Why:** Every part is a liability: something that can fail, be compromised, or need maintenance.
**Check:** New dependencies and new BOM parts are justified in the change that adds them.

## ENG-P-10 — Substrate independence
Core guarantees do not depend on a particular vendor, model, tool, or part.
**Why:** Vendors, models, and parts change faster than the guarantees they are meant to support.
**Check:** Vendor-specific code sits behind an interface. Critical parts have a second source or a documented single-source risk.

## ENG-P-11 — A human is accountable
At every threshold where consequences outlast the moment, a named human signs off.
AI and automation contribute. They do not hold authority.
**Why:** Accountability has to rest with someone who can be held to it.
**Check:** Releases, security-related merges, and hardware sign-offs carry a
named human approver. Other merges into `main` carry passed required checks,
no open question, and traceability to a named human accountable for the line.
Refined by ENG-DEC-015: releases, security-related merges, and hardware
sign-offs carry a named human approver. Other merges into `main` carry
their evidence (required checks passed, no open question) and trace to a
named human accountable for the line (ENG-STD-005 §2.3, §2.6).

## ENG-P-12 — Pressure does not open gates
Deadlines, demos, customers, and "just this once" are not bypass conditions.
**Why:** If pressure can open a gate, the gate offers no protection.
**Check:** Work done without an open gate is recorded as a violation of at least HIGH severity and backfilled honestly. A known vulnerability in released code remains CRITICAL.
Refined by ENG-DEC-015: work done without an open gate is recorded as a
violation of at least HIGH severity (ENG-STD-006 §2.3 e) and backfilled
honestly. CRITICAL is kept for a known vulnerability in released code.

## ENG-P-14 — Look before you build
Before original work, find what already exists: knowledge, technology,
standards, products, research. Then decide, and record, whether to reuse,
integrate, adapt, procure, collaborate, research, or build. Operating
systems are the first prior art to search for scheduling, isolation,
protection, recovery and replaceable interfaces: what they solved is
replicated and made to integrate, not reinvented (OSTEP).
**Why:** Most problems have been met before. Rebuilding what exists costs
time and repeats old mistakes; a novelty claim without a search is a guess.
**Check:** Original development traces to a recorded build-versus-reuse
decision that names the sources searched, the date, and why each existing
option was not enough.

## ENG-P-15 — Authority is bounded by evidence
A system acts only within what its evidence supports. For a machine that
moves in the world, autonomy stays inside a validated operating envelope
with a defined safe state, and shrinks as evidence of deviation grows. The
domain defines the envelope; no number is universal. This extends ENG-P-08
and ENG-P-11 from software to physical systems.
**Why:** Software can be rolled back; a physical action often cannot.
Authority that outruns its evidence is how machines hurt people.
**Check:** Anything that drives an actuator has, before BUILD, a recorded
operating envelope, its deviation measures, its safe state, the monitor
independent of what it monitors, and the protocol for re-authorisation.

## ENG-P-16 — Lifecycle and access are design inputs
Energy, materials, maintenance, lifecycle cost, repairability and who can
afford and own the result are assessed when a system is specified, not
after it ships.
**Why:** A system that works but cannot be repaired, afforded or owned by
the people it is for does not serve the North Star.
**Check:** A SPEC records the assessment and its evidence. It is reviewed,
not a pass/fail gate (ENG-DEC-016).

---

## Amendment Log

| Date       | Change                                    | Ref         |
|------------|-------------------------------------------|-------------|
| 2026-11-07 | Initial 12 principles, derived from contextos practice | ENG-DEC-001, ENG-DEC-003 |
| 2026-11-08 | Add ENG-P-13 Unix discipline as the ground | ENG-DEC-005 |
| 2026-11-22 | ENG-P-11 check refined: human approver on releases, security merges and hardware sign-offs; evidence on other merges | ENG-DEC-015 |
| 2026-11-22 | ENG-P-12 check refined: a bypassed gate is at least HIGH; CRITICAL kept for known vulnerabilities | ENG-DEC-015 |
| 2026-11-22 | ENG-P-13 renamed the software ground; add ENG-P-14 Look before you build, ENG-P-15 Authority is bounded by evidence, ENG-P-16 Lifecycle and access are design inputs | ENG-DEC-016 |
| 2026-12-10 | ENG-P-11 check corrected: named approver on releases, security-related merges and hardware sign-offs; evidence and accountable human on other merges into `main` | ENG-DEC-025 |
| 2026-12-10 | ENG-P-12 check corrected: a known vulnerability in released code remains CRITICAL, without limiting CRITICAL to that condition | ENG-DEC-026 |
