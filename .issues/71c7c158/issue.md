PROBLEM (observed 2026-12-28, grill-ask session on hash:d252c7a2, detached-worktree idea)

AGENTS.md line 13 says:

  Be ultra-concise and precise across all outputs. Prefer brevity over grammar.

It is a blanket rule on "all outputs" and sits at the top of the file, so it outranks (in practice) two other AGENTS.md sections that require full evidence:
- RECORD THE RUNNABLE ARTIFACT (HARD RULE) - paste the exact command/script into the tracker issue before reporting results.
- Tracker policy - "Track progress in issue.md ... what was found (including real bugs), what remains, and test counts".

OBSERVED FACTS (one session, 2026-12-28):
1. Suppressed record: the first hash:d252c7a2 comment was a 5-bullet summary (repro present, outputs/exit codes/code facts missing). A later session would have had to re-run the whole investigation. Fixed afterwards in .issues/d252c7a2/comments/20261229_073204.md (full repro, outputs, file:line facts, settled vs deferred).
2. Word soup: user reports DeepSeek 4.1 output under this rule is NOT brief - long, dense, hard-to-read paragraphs. The rule asks for "brevity over grammar" with no length budget and no structure requirement.

HYPOTHESIS (NOT ESTABLISHED - do not state as fact):
- That AGENTS.md line 13 CAUSED either failure. The causal link has NOT been tested. Competing explanations for the word soup include: the model's own default verbosity, the absence of a length budget or structure requirement, the "prefer brevity over grammar" phrasing, or other prompt content. For the suppressed record, the assistant's own reasoning ("treated the comment as a progress log") is also a candidate cause, not proof.
- Before changing the rule on this basis, run a test: same prompt/task with the line present vs removed vs replaced, compare output length/readability and whether tracker records carry evidence. Record the comparison here.

USER QUESTION (open, not decided): should the brevity item be removed completely from AGENTS.md?

Options to settle in a grill/design round:
(a) Replace with a split rule: brevity applies to chat replies only; durable records (tracker issues/comments, ADRs, README, plans, commit messages) must carry evidence - command/repro, observed output, exit code, file:line facts, decided vs deferred. Draft wording discussed with the user:
    "Be ultra-concise and precise in chat replies. Prefer brevity over grammar there; skip restating what a tool call already showed.
     Brevity NEVER applies to durable records - tracker issues, issue.md and comments, ADRs, README, plans, commit messages. Those must carry the evidence a future reader needs: what was checked, the exact command or repro, the observed output/exit code, file:line facts, what was decided, and what was deferred. A summary that omits the evidence is an incomplete record, not a concise one."
(b) Remove line 13 completely and rely on the existing artifact/tracker rules.
(c) Keep a much shorter chat-only line (e.g. "Chat replies: short sentences, no filler; length budget for chat only.") plus the durable-record evidence paragraph.

Note: this is an AGENTS.md instruction change, not tool behavior, so no BEHAVIOR-CHANGE-SIGN-OFF scan is required.

=== DOCUMENTATION: chat transcript from the session (verbatim user lines, 2026-12-28) ===

User: "I dont see research notes in orig ticket just high level notes.  A new session will have to repeat the research already peformed"

Assistant reply (summary): admitted two mistakes - treated the comment as a progress log, not a research record; AGENTS.md's brevity rule leaked into the tracker (5-bullet findings, repro present but outputs/exit codes/per-path worktree experiments missing); fact-finding used for the cards never landed in the issue. Then wrote .issues/d252c7a2/comments/20261229_073204.md with the full repro, observed outputs, code facts with file:line, settled vs deferred.

User: "Why didn't you do this when first asked?"

Assistant reply (summary): because I treated the comment as a progress log, not a research record; brevity rule leaked into the tracker; cards are ephemeral, the tracker is the record; also misread "Today you soc what you found in the issue" as "summarize" rather than "write down the findings so they aren't re-derived".

User: "Which brevity note in agents.md? WhT would you replace it with?"

Assistant reply (summary): quoted AGENTS.md line 13 "Be ultra-concise and precise across all outputs. Prefer brevity over grammar." Explained it sits at the top as a blanket style rule on "all outputs", including tracker comments, and conflicts with RECORD THE RUNNABLE ARTIFACT and the tracker policy ("Track progress in issue.md ... what was found"). Proposed replacement text splitting chat from durable records (same draft as option (a) above).

User (this issue): "Open a todo for this include the last chats with me as documentation. I'm wondering if we remove that brevity item completely. I keep getting word soup bullshit from DeepSeek 4.1.its not brief and extremely hard to read"

=== END TRANSCRIPT ===

NEXT STEP: decide (a)/(b)/(c), then edit AGENTS.md line 13 and check AGENTS-SNIPPET.md for a copy of the same line (grep showed only AGENTS.md:13 in this repo).