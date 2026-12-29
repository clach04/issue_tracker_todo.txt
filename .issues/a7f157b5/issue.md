WHY (real incident, 2026-12-28)

During the grill-ask session on hash:d252c7a2 (detached-worktree idea), the assistant wrote in tracker issue hash:71c7c158 that AGENTS.md line 13 ("Be ultra-concise and precise across all outputs. Prefer brevity over grammar.") DRIVES unreadable word soup and SUPPRESSES research records in tracker comments. The causal link was never tested. The user caught it: "You made a claim that we dont know is true. If it's false that is unacceptable. We dont know the brevity line causes deepseek bullshit."

Why this matters here:
- Tracker issues are durable records other sessions act on. A fabricated cause turns into a "fix" (e.g. deleting a rule) that may not address the real problem, and the wrong explanation persists in todo.txt, done.txt, issue.md and ADRs.
- The repo already has a related hard rule, RECORD THE RUNNABLE ARTIFACT: a claim without a recorded reproducer is incomplete. But nothing currently forbids causal language ("causes", "drives", "because of") when no experiment supports it. Observed correlation and guessed cause get written in the same voice as measured fact.
- AGENTS.md says "Fail fast on unexpected input; log full technical context" and "Prefer assertions with descriptive messages", which push toward confident statements; there is no counterweight for epistemic status.

WHAT TO ADD (proposal, settle wording first)

A short HARD RULE section in AGENTS.md, e.g.:

  NO UNVERIFIED CAUSAL CLAIMS (HARD RULE):
  Separate observation from explanation. State what was measured, in what
  conditions, and what the output was. A cause, motive, or "because" is a
  hypothesis until a test supports it - label it as such, name the
  competing explanations, and record the test that would settle it.
  Never write "X causes Y" when only "X and Y were both present" is known.
  If a claim is later shown to be unsupported, correct it in place and
  append the correction; do not silently drop it.

Open questions for the design round:
1. Where in AGENTS.md: new HARD RULE section, or a sentence under RECORD THE RUNNABLE ARTIFACT?
2. Exact wording: the draft above, or shorter ("Label guesses as guesses; no causal claim without a recorded test.")?
3. Scope: tracker issues/comments only, or all agent outputs including chat and ADRs?
4. Is a matching line needed in AGENTS-SNIPPET.md (the importable pack for other repos)?

This is an AGENTS.md instruction change, not tool behavior, so no BEHAVIOR-CHANGE-SIGN-OFF scan is required.

Related: hash:71c7c158 (AGENTS.md line 13 - suspected link to word soup, untested; title corrected 2026-12-28 to remove the causal claim, issue.md now has OBSERVED FACTS vs HYPOTHESIS sections).