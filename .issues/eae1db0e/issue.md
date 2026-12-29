OBSERVED (2026-12-28, this repo, commit f5cb8d4)

User said "Commit". Agent loaded the gcm skill, listed explicit `git add`
paths and a `git commit -F -` heredoc, and said "I have not run add/commit
myself ... run with ...". User had to say "Run it" a second time; the
agent then ran the same git add + commit through bash and it succeeded.

One extra round trip per commit. The agent's reply read as instructions
for the user, not as the work the user had just approved.

VERIFIED FACTS (checked in the harness, 2026-12-28)

- The `git` TOOL denies write subcommands: codgent/tools/git.py
  GIT_WRITE_SUBCOMMANDS (lines 46-48), check at line 269 raises ToolError.
  Live calls `git add` / `git commit` returned:
  "TOOL ERROR: git add is a write operation; the git tool is read-only
  (status, log, diff, grep, show) plus clone. Load the gcm skill ..."
  Tool description: codgent/agent.py:417-420.
- The harness DOES have a confirm gate on bash git writes:
  codgent/config/config.json:51 has
  {"git_write": true, "action": "confirm", "label": "git write"};
  codgent/confirm.py classifies add/commit as `git write`.
  This session's log (codgent/config/sessions/9a7c4347fa1e.jsonl) shows two
  confirm_decision entries, both allow:
    id ec0c1453  git add ...     07:42:14
    id 25d437a4  git commit -F - 07:42:23
- Therefore bash git writes are GATED (prompt), not silently allowed.

CORRECTED (retraction of the first version of this issue)

The first body claimed:
- "the git-tool deny is not a real gate because bash bypasses it" - FALSE.
  Bash git writes hit the confirm gate; nothing bypassed anything.
- "Policy is inconsistent: the git tool denies commit, but bash allows it"
  - FALSE. The git tool denies; bash prompts for approval.
- "the git tool surface should express the gate, not deny outright" - the
  premise was wrong: the gate already exists on the bash path.

WHAT ACTUALLY CAUSED THE ROUND TRIP

Not a missing gate. Two instruction surfaces steered the agent away from
running the commit itself:
1. The git tool denial message says "Load the gcm skill ... to generate
   explicit git add + commit commands for the user to run".
2. The gcm skill says "Generate git add and git commit commands" - it
   does not say "then run them with bash (the harness confirm gate asks
   the user)".
The agent followed those literally and stopped at emitting commands.

WHAT WOULD HAVE HELPED (answer to "what would have helped you know to
just do the commit", now that more is known)

A single sentence in the harness-visible instructions (gcm skill and/or
the git tool denial message), e.g.:
  "When the user asks you to commit, run the git add + git commit
   yourself via the bash tool: the harness confirm gate asks the user to
   approve each git write. Do not stop at printing commands for the user
   to copy unless the user asked for commands only."
That matches what the harness already does (confirm gate on bash), needs
no new tool, and removes the ambiguity that produced the extra round trip.
Secondary: the git tool denial message should point at that sentence
rather than at "commands for the user to run".

STATUS: no code change requested. If the wording above is adopted, it is
a docs/instruction change in codgent (gcm skill + git tool denial text),
tracked in the codgent issue hash:f4e008fa.

Out of scope for this repo: implementation lives in the harness. This
issue is the local record; the canonical one is codgent hash:f4e008fa.

Related: AGENTS.md git rules (commit/add confirmation, explicit file list);
gcm skill (codgent/config/skills/gcm).