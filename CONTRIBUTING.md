# Contributing to eng-principles

Thank you for looking. This repository holds the engineering principles and
standards that every project here inherits. The full rules for every
contributor, human or automated, are in [AGENTS.md](AGENTS.md). This page is
the short version.

## Before you start

- **Read [CHARTER.md](CHARTER.md).** A rule may be refined; its bar may never
  be lowered (CHARTER: The bar).
- **Is it already known?** Check the [issues](https://github.com/praveenprk/eng-principles/issues),
  [DECISIONS.md](DECISIONS.md) and [docs/QUESTIONS.md](docs/QUESTIONS.md).

## How a change gets in

1. **Questions first.** A change that needs the governor's judgment opens a
   `Q-NNN` entry in docs/QUESTIONS.md, with options and a recommendation, and
   a `PROPOSED` ENG-DEC entry in DECISIONS.md. The `questions` check fails
   while any entry is OPEN; that is intended.
2. **The governor answers on the pull request.** Only then is the answer
   recorded and the decision marked ACCEPTED. A contributor never marks a
   question answered. Text applied before the answer is marked "pending Q-NNN".
3. **Every change to PRINCIPLES.md or standards/** has an ENG-DEC entry and an
   Amended or Amendment Log line.

## Your pull request

- **Branch:** `type/ANCHOR-description`, from `main`. Never commit to `main`.
- **Title and commits:** `type(scope): description — ANCHOR`. Under ENG-DEC-021, the shared check waives the anchor only when the PR author is `dependabot[bot]`, the title has Dependabot's version-bump shape, and the commit is by Dependabot's noreply author and verified by GitHub as signed by GitHub itself. All other commits must use the anchored format.
  - Types: feat, fix, test, refactor, docs, chore, design, and `ci` for workflow changes (this repository adds it; ENG-STD-005 §1.2).
  - An anchor is a register entry that exists: `ENG-DEC-016`, `ENG-STD-009`,
    `ENG-P-14`, `Q-016`.
- **Install the hooks once per clone:** `hooks/install`. Never bypass them.
- **No co-author or tool-attribution lines** in commits or the description.
- **Merging** (AGENTS.md: Roles):
  a pull request merges into `main` once every required check passes and no
  question is OPEN. A pull request labelled `security` waits for the
  governor. A pull request that only records a governor's ruling also needs
  the master review's ok (ENG-DEC-022). The governor promotes `main` → `stable`
  and tags releases there.

## Checks you can run locally

```sh
sh hooks/test                 # hook tests
sh hooks/check-questions      # fails while a question is OPEN
python3 audit/selftest.py     # audit self-test, offline
# CI's lint job (governance.yml, job lint) also runs, on the files you touch:
ruff format --check audit/
ruff check audit/
shellcheck -s sh hooks/check-pr hooks/check-questions hooks/commit-msg \
  hooks/install hooks/pre-push hooks/test
shfmt -d -i 4 -ci -sr hooks/check-pr hooks/check-questions hooks/commit-msg \
  hooks/install hooks/pre-push hooks/test
```

## Citations

Cite an external standard only as far as you have read it, and say how far
(REFERENCES.md). Do not copy licensed text.
