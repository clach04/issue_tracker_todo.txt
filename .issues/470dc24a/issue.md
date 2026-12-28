Deferred from hash:d2b6b1cf grill session (2026-11-11).

Goal: a convention so duplicate/related issues can reference each other - at minimum LINK:hash:<hex> key-value pairs, possibly DUPE:hash:<hex> - present in todo.txt lines, issue.md bodies, and comment files.

Open questions: exact token syntax, resolver interaction (should show/close resolve LINK:/DUPE: hashes or treat as informational), whether duplicates get closed directly or via the parent, doc placement (ADR vs CONTEXT.md), and any todo.py subcommand support. Spawn source: user closed hash:b8e9d849-like work manually after the fact and wants generic parent/duplicate handling; hash:d2b6b1cf proved a bare close does not capture the dup-of relationship. Recommend a dedicated grill session (docs/plans + ADR) before implementing.

existing Key/Value pairs:

  * https://github.com/too-much-todotxt/spec/issues/23
  * https://github.com/todotxt/todo.txt/issues/8
  * https://github.com/mpcjanssen/simpletask-android/blob/master/app/src/main/assets/index.en.md#extensions
  * https://docs.google.com/spreadsheets/d/11nqV2j8qc_O5SVsvkZ2JGZP98CABLQ6EwBxAQQi7Huc/edit?usp=sharing

extracted 2026-12-26 16:48 from https://github.com/too-much-todotxt/spec/issues/23

similar to https://github.com/todotxt/todo.txt/issues/8
Potentially related https://github.com/todotxt/todo.txt/pull/79
Also see [todo.txt clients and tags google sheet](https://docs.google.com/spreadsheets/d/11nqV2j8qc_O5SVsvkZ2JGZP98CABLQ6EwBxAQQi7Huc/edit?gid=0#gid=0)

## From spec

Current spec mentions two ideas/suggestions/conventions for key value:

  * `pri`
      * Example; `pri:A` - https://github.com/todotxt/todo.txt/issues/8#issuecomment-1249748114
  * `due`
      * Example; `due:2010-01-02`
      * `due:YYYY-MM-DD` to represent the due date
      * seen in [topydo](https://www.topydo.org) (configurable), [Simpletask](https://github.com/mpcjanssen/simpletask-android), [github-todotxt](https://github.com/evanp/github-todotxt), j todo shell, [effitask](https://github.com/sanpii/effitask), it

## Seen in the wild

  * `t:YYYY-MM-DD` Start/threshold date - https://github.com/todotxt/todo.txt/issues/8#issuecomment-327920081 and https://github.com/todotxt/todo.txt/issues/8#issuecomment-327935189
      * The t tag gives a start date to an item (also called a threshold, hence the t). It's another way of filtering.
      * seen in [topydo](https://www.topydo.org) (configurable), [todo.txt CLI](https://github.com/todotxt/todo.txt-cli) (with add-on), [Simpletask](https://github.com/mpcjanssen/simpletask-android), j todo shell, [effitask](https://github.com/sanpii/effitask)
  * `issue` - https://github.com/todotxt/todo.txt/issues/8#issuecomment-330323608
      * `issue:organization/repo#number` - seen in [github-todotxt](https://github.com/evanp/github-todotxt)
  * `comp` - completion progress - https://github.com/todotxt/todo.txt/issues/8#issuecomment-799688735
  * Recurrence - https://github.com/todotxt/todo.txt/issues/8#issuecomment-1243049680
      * `rec` Recurrence with `rec:\+?[0-9]+[dwmyb]` as described [here](https://github.com/bram85/topydo/wiki/Recurrence) and [here](https://gitlab.com/dbeniamine/todo.txt-vim#recurrence) but with a twist.
          * By default Simpletask will use the date of completion for recurring as described in the link. However if the rec includes a plus (e.g. `rec:+2w`), the date is determined from the original due or threshold date.
          * `rec:1b` will recur after 1 weekday (mnemonic *b*usiness-day).
          * The format is described by a regular expression, so in words the syntax is `rec:` followed by an optional `+` then 1 or more numbers and then followed by one of `d`ay, `w`eek, `m`onth or `y`ear. For example `rec:12d` sets up a 12 day recurring task.
          * seen in [topydo](https://www.topydo.org), [Simpletask](https://github.com/mpcjanssen/simpletask-android), j todo shell, [effitask](https://github.com/sanpii/effitask), it
              * Android SimpleTask, from https://github.com/mpcjanssen/simpletask-android/blob/master/app/src/main/assets/index.en.md#extensions (as of 2022-09-11):
  * Hidden tasks with the specified tag `h:1`, this allows dummy tasks with predefined lists and tags so that lists and tags will be available even if the last task with the tag/list is removed from `todo.txt`. These tasks will not be shown by default. You can temporarily display them from the Settings. also see `hide`
      * seen in [topydo](https://www.topydo.org) (configurable), [Simpletask](https://github.com/mpcjanssen/simpletask-android), j todo shell, [effitask](https://github.com/sanpii/effitask), it
  * `uuid` - also see `id`
      * seen in SimpleTask
  * `id` - https://gitter.im/todotxt/Lobby?at=6284470aeaf3267f8566d9e3 and https://docs.google.com/spreadsheets/d/11nqV2j8qc_O5SVsvkZ2JGZP98CABLQ6EwBxAQQi7Huc/edit?usp=sharing
      * Some use incrementing integers, others uuid
      * seen in j todo shell
  * `p` - related parent id
      * seen in [topydo](https://www.topydo.org) (`id` / `p`)
  * `blocks` - https://gitter.im/todotxt/Lobby?at=6284470aeaf3267f8566d9e3
  * `wait` - Hide until wait date, essentially an expected start date - https://lwn.net/Articles/824608/
      * Example: `"due:friday wait:due-12h"`
      * Also see `t`
  * `star` / `f` - Star (to add a special mark to a todo item)
      * `star` - seen in [topydo](https://www.topydo.org) (configurable; increases importance, bumping it higher on the to-do list)
      * `f` - seen in [effitask](https://github.com/sanpii/effitask)
  * `pp` - Postponed
      * seen in j todo shell
  * `url` / `link` - Link
      * `url` - seen in [topydo](https://www.topydo.org)
      * `link` - seen in j todo shell
  * `e` - Effort
      * seen in j todo shell
  * `note` - Note
      * seen in [todo.txt CLI](https://github.com/todotxt/todo.txt-cli) (with add-on), [effitask](https://github.com/sanpii/effitask)
  * `color` - Color
      * seen in "it" (todo-it?) - https://docs.google.com/spreadsheets/d/11nqV2j8qc_O5SVsvkZ2JGZP98CABLQ6EwBxAQQi7Huc/edit?usp=sharing

TODO copy/paste my comments here. Then either new (linked) file or include in spec.
