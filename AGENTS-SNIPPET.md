# AGENTS.md snippet - issue tracker workflow rules

A copy/paste pack for using the vendored `todo.py` issue tracker
(https://github.com/clach04/issue_tracker_todo.txt) with coding agents in
OTHER repositories. It carries the tracker-workflow rules this project's
own `AGENTS.md` section evolved, translated to plain CLI commands.

How to import: paste the block below into your project's `AGENTS.md`
(or `.agents/` instructions file). Each rule carries its reason inline,
so nothing else needs to be read for the rules to work. Trim rules that
do not fit your project; keep the filing, progress, and close rules -
they are the ones whose absence costs real rework.

Some coding agents have native issue-tracker tools that wrap these CLI
commands (add/list/show/comment/close/hash). If yours does, use the
tools and map each rule's command onto the matching tool; the rules
themselves do not change.

```text
## Issue tracker workflow (todo.py)

The store is todo.txt + done.txt + .issues/ at the repo root. Run the
CLI from the repo root: python3 todo.py <cmd> (or py -3 on Windows).
If cwd differs, set TODO_TRACKER_DIR=<repo root>.

- File deferred or observed work as issues the moment it is spotted -
  including meta-tasks about the project itself (docs, process), not
  only code bugs. Unrecorded work is lost work.
  Command: todo.py add 'title' -d 'details'
- File work, not steps. One issue per outcome someone might act on or
  search for later ("web UI tests fail under CRLF checkouts"), not per
  step of getting there. A fix you complete and verify in the same
  session needs no issue; the commit message is its record. If you
  would close it within the hour, it was a task, not an issue.
- Always pass -d so the issue needs no context to act on: what/why,
  repro or spawn source, references to plans/ADRs/issues. The one
  exception: a self-contained one-liner ("typo in README line 12",
  "rename this flag") whose title IS the body - file it title-only
  and close it bare; a body that just repeats the title adds nothing.
  If in doubt, write the body.
- Before filing, list and scan for the title: todo.py list. Overlapping
  sessions file duplicates hours apart, and each duplicate repeats the
  investigation. On a suspected overlap, say "this overlaps issue X"
  and let the user decide - never auto-close on a title match.
- Resolve issues by the explicit hash:<hex> identifier printed by add
  and show - in scripts, docs, and comments. Line numbers shift when
  issues close; titles drift when edited. Never duplicate or hand-edit
  a hash: token - a token on two lines makes one issue unreachable.
- Tags: +project and @context where clearly applicable, not on every
  filing. Status can ride the @context slot (e.g. @blocked).
- Close what you finish. Fixing a tracked issue is not enough: the
  issue must be closed too, or it lingers open forever.
  Command: todo.py close hash:<hex>
- Close with reasoning. Before closing, log a "Closed <date>:
  <reasoning>" entry (comment first, or appending to
  .issues/<hash>/issue.md if a project prefers it; original content
  stays untouched, reasoning goes after a blank line): what was
  decided (fixed / not-a-bug / deferred / duplicate), the evidence,
  and any issue spawned by the investigation. A bare close loses the
  audit trail.
- Track progress in stages. After each stage, log a
  "Progress (<date> <HH:MM>):" entry - what was done, what was found
  (including real bugs), what remains, and test counts. Heading needs
  date plus time (or an evidence ref: test command and result, commit
  hash, file:line); a bare date does not order two same-day entries.
  Log it as a comment first (todo.py comment hash:<hex>
  'Progress (<date> <HH:MM>): ...' - one timestamped file under
  comments/, greppable and append-only); appending to
  .issues/<hash>/issue.md is also valid if a project prefers it.
  Quote the timestamp of the comment file the tool prints
  (comments/YYYYMMDD_HHMMSS.md) rather than guessing. Never close
  silently mid-work: the Progress entry says what remains.
- Record recommendations on the issue, not just in chat: design
  choices, trade-offs, effort estimates, "defer this" advice are lost
  otherwise. Log a "Recommendations (<date>):" entry - comment first
  (todo.py comment hash:<hex> 'Recommendations (<date>): ...'), or
  issue.md if a project prefers it. Attribute each recommendation to
  its author (agent name/model and date). Blank lines between
  entries; prefer short lines over long paragraphs.
- Link related issues explicitly by hash:<hex>. When one issue spawns
  another, add the link in both directions once both exist: in
  issue.md and in the closing comment. A one-line "Spawned: hash:<hex>"
  / "Parent: hash:<hex>" is enough.
- Comments: todo.py comment hash:<hex> 'text' (or '-' to read the body
  from stdin). Comments under .issues/<hash>/comments/ are the
  chronological log; appended sections in issue.md are the issue's
  record. For log-shaped entries (Progress / Recommendations / Closed),
  comment first.
- Fenced blocks and checklists can be bulk-imported from a markdown
  plan: md2todo.py file.md (--dry-run previews; default imports
  top-level items only).
- Changing how the tracker parses or resolves issues (hash tokens,
  line rules, output, exit codes) is a behavior change: state old rule,
  new rule, and who breaks, and get explicit user approval BEFORE
  implementing. A filed "fix direction" is a proposal, not approval.
  After the change, run an old-vs-new scan over every todo.txt/done.txt
  line and report the diff. A green test suite alone is not approval.
  Record the exact scan/repro command in the issue before reporting
  results; a doc that says "run a scan" must name a runnable command or
  a repo file, never a procedure with no artifact.
```

Related reading: `README.md` (full CLI reference: priority filter
grammar, store relocation, UTF-8 behavior, hash minting) and the
`docs/adr/` directory (design decisions and their trade-offs).
