Grill-ask session 2026-12-13 settled the design for a one-file, root-level, copy/paste pack that lets users of OTHER repos import the tracker workflow rules codgent's AGENTS.md evolved.

What/why: codgent's AGENTS.md tracker policy (issue_* tools, close-with-reasoning, dedup-before-filing, full parity after docs/plans/issue-tracker-policy-refresh.md) is the most complete ruleset for this tracker, but it lives in codgent and assumes harness tools. Users of upstream repos have nothing to paste.

Settled design:
- ONE file: AGENTS-SNIPPET.md at this repo root (docs/ rejected: internal-only docs; two-file MINI-README rejected: agents don't follow links, so inline the whys).
- Shape: short intro (what it is, how to import: paste the fenced block into your project's AGENTS.md), then ONE fenced block.
- Content: full codgent tracker-policy parity translated to CLI (todo.py add -d / comment / list / close), rules carry one-clause inline whys, codgent-internal hash:<hex> refs stripped.
- CLI-first, but one line noting agents with native tracker tools should map the commands onto them.
- Close out: link it from README.md and from this repo's AGENTS.md tracker section.

Reference session: codgent, Codgent z-ai/glm-5.3-flash, grill-ask 2026-12-13.