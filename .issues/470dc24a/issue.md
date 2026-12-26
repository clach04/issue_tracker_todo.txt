Deferred from hash:d2b6b1cf grill session (2026-11-11).

Goal: a convention so duplicate/related issues can reference each other - at minimum LINK:hash:<hex> key-value pairs, possibly DUPE:hash:<hex> - present in todo.txt lines, issue.md bodies, and comment files.

Open questions: exact token syntax, resolver interaction (should show/close resolve LINK:/DUPE: hashes or treat as informational), whether duplicates get closed directly or via the parent, doc placement (ADR vs CONTEXT.md), and any todo.py subcommand support. Spawn source: user closed hash:b8e9d849-like work manually after the fact and wants generic parent/duplicate handling; hash:d2b6b1cf proved a bare close does not capture the dup-of relationship. Recommend a dedicated grill session (docs/plans + ADR) before implementing.

existing Key/Value pairs:

  * https://github.com/too-much-todotxt/spec/issues/23
  * https://github.com/todotxt/todo.txt/issues/8
  * https://github.com/mpcjanssen/simpletask-android/blob/master/app/src/main/assets/index.en.md#extensions
  * https://docs.google.com/spreadsheets/d/11nqV2j8qc_O5SVsvkZ2JGZP98CABLQ6EwBxAQQi7Huc/edit?usp=sharing
