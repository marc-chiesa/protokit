# Changelog

All notable changes to `protokit` are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/).

> **Pre-1.0 stability disclaimer.** `protokit` is pre-1.0. Minor-version
> releases may include breaking changes to public Python APIs and
> machine output formats (JSON, JUnit, SARIF). Breaking changes are
> flagged in `BREAKING`-prefixed section headings below (formats vary
> across the changelog: `### Changed — BREAKING`, `### BREAKING (D5 U3 ...)`,
> etc.). Consumers should pin to a specific minor version (e.g.,
> `protokit~=0.15.0`) until 1.0 ships. The 1.0 release will **define
> the stable public surface** and commit to semver compatibility for
> that surface.

## Unreleased (0.17.0)

### Fixed

- **A selector means one thing in every spelling and policy** (audit findings
  V12, V13 and U8-5). A bare name such as `"name"` now selects that field at
  any depth under `ignore_fields`, `treat_as_map`, `treat_as_set`,
  `set_float_comparison(selector=)`, the matchers' `ignore` / `as_set` /
  `approximately(selector=)`, and `FieldSelector.of`, and a dotted path
  selects one location from the root. In 0.16.0 the string form of
  `ignore_fields` and `treat_as_map` applied a bare name at any depth while
  every other form matched only the top level, so a nested field a caller
  meant to ignore, relax or compare as a set was compared as if no policy
  applied. A path-form `FieldSelector` given to `ignore_fields` now registers
  exactly as its string. The registration checks use the same rule, so each
  of these now raises `ValueError` (and `protokit diff` exits 2) where 0.16.0
  accepted it and then ignored one of the two policies:
  - `treat_as_map("items", key="id")` beside `treat_as_set("outer.items")`;
  - `treat_as_map("items", key="id")` beside `treat_as_map("outer.items", key="other")`
    (the same key is accepted);
  - ignoring a map field at another depth (`ignore_fields("items")` beside
    `treat_as_map("container.items", ...)`), or its key at a deeper path
    (`container.items.id` under `treat_as_map("items", key="id")`, which
    made two messages differing only in that key compare equal).

  An ignore beside a `treat_as_set` or a float overlay on the same field is
  still accepted, and the ignore wins.
- **Empty and bracketed selectors are refused at every entry point** (audit
  finding V13, including `treat_as_map`). An empty selector parses to the
  root path, which would select every field; a bracketed one (`ratios[0]`)
  named one element, but matching ignores brackets, so 0.16.0 applied it to
  every element (`treat_as_map("items[0]", ...)` matched nothing and kept
  positional pairing). `FieldSelector` construction, `ignore_fields`,
  `treat_as_set`, `treat_as_map`, `set_float_comparison(selector=)` and
  `MatchPolicy` construction now raise `ValueError` for both, and
  `protokit diff --ignore ''` exits 2.
- **`FieldPath` enforces its grammar** (audit finding V8). `FieldPath.parse`
  stored whatever sat between `[` and `]`, so `items[+1]`, `items[TRUE]` or
  `labels[env]` (for `labels["env"]`) parsed, and a `--filter` with a
  mistyped key matched nothing. It now raises `ValueError`, so `protokit diff
  --filter` and `protokit compat --ignore` exit 2. `FieldPath.child` refuses a
  name with a dot outside parentheses, which printed as two segments.
- **Every path the differ writes parses back** (audit findings C19-C1 and
  C19-C1b). A string map key's control characters (newline, carriage return,
  ESC and every other character `str.isprintable` rejects) are escaped in the
  path (`labels["a\nb"]`), so one difference prints as one line in the human
  and JUnit reports and a key cannot write to the terminal. A `treat_as_map`
  key of type `bytes` renders as `b"\x00a"` (0.16.0 printed Python's
  `b'\x00a'`, which the grammar could not read), and float keys, NaN and
  infinities included, render as `1.5`, `nan`, `inf`. The grammar reads each
  form back, so `--filter` works on every path the differ reports. A field
  name outside the identifier rules, which only a hand-built descriptor set
  under pure-Python can hold, is written as it is, and `DiffResult.filter`
  matches such a diagnostic by the leading segments that do parse instead
  of raising. A `--filter` the user types still has to follow the grammar.
- **`treat_as_set` pairs elements under the caller's configuration** (audit
  findings V28, C08-C2, C08-C2b, C04-C3 and C04-C4). 0.16.0 decided whether
  two message elements pair with a default differencer, so pairing dropped
  `ignore_fields`, `MessageFieldComparison.EQUAL` and nested `treat_as_set` /
  `treat_as_map` policies: elements that differed only in an ignored field
  were reported as REMOVED and ADDED under a field that had not changed, and
  under EQUAL an element whose field was unset paired with one whose field
  was set to its default (through a proto2 group too). Pairing now applies
  the ignore rules (bare, dotted, predicate and extension forms), the presence
  mode and the nested policies. Floats still compare exactly while pairing,
  so elements a float tolerance would call equal stay unpaired, and the
  pairing does not depend on element order. Each chosen pair is then
  compared with the full configuration and reported at the left element's
  index, so:
  - hooks run on the elements of chosen pairs, once per field, and never
    while candidates are tried (0.16.0 ran none on paired elements);
  - a schema change inside paired elements (`TYPE_CHANGED`,
    `FIELD_NUMBER_CHANGED`, `CARDINALITY_CHANGED`) no longer stops them
    pairing and is reported once per pair, where 0.16.0 reported every field
    of both elements as REMOVED and ADDED;
  - a `max_depth` cut inside paired elements appears in `truncated_paths`.
    Elements that differ only below the cut still do not pair;
  - under `set_partial()` a paired element is still compared in full, as
    partial does not apply inside a set field, so a schema change in it is
    reported.

  Candidates are tried at the set field's path with no element index, since
  pairing is what decides the index, so a predicate selector that tests the
  index applies to the chosen pair and not to the choice of partner. A
  `DuplicateKeyError` or `MissingKeyError` from a nested `treat_as_map` names
  the element that holds the bad key. Applying the nested policies while
  pairing brings a depth limit for sets nested in their own elements (Known
  issues).
- **Cross-pool enum values compare by number** (audit findings U8-2 and V14).
  0.16.0 called two values equal when their names or their numbers matched,
  which is not an equivalence relation, so `treat_as_set` over cross-pool
  enums (bare or inside message elements) paired the same multiset in one
  element order and reported REMOVED and ADDED in the other. A value renamed
  under the same number is still equal, now with a warning naming both
  names; a name moved to a new number is now MODIFIED (0.16.0: equal, with
  a warning), since bytes written with one number do not decode to the
  other.
- **A `compare()` made from inside a hook on the same differencer** no
  longer leaves the outer call's later hooks reading `None` pools: each call
  restores the one it interrupted.
- **Keyed and map comparisons across schemas neither crash nor mis-pair**
  (audit findings U8-3, U8-4, C04-C1, C10-C4 and E06-C5):
  - A map key that one side's integer key type cannot hold, such as `-1`
    in a `map<int32, _>` against a `map<uint32, _>`, is reported REMOVED or
    ADDED like any other unmatched key. 0.16.0 raised `ValueError: Value out
    of range` out of `compare()`, and `protokit diff` exited 2.
  - `treat_as_map` on a field only one schema declares keys its elements as
    the two-sided comparison does: paths read `items[id="a"].value`, and
    duplicate or missing keys raise `DuplicateKeyError` or `MissingKeyError`.
    0.16.0 used index paths there and raised nothing, so `protokit diff
    --treat-as-map items id` reported duplicate keys as differences and
    exited 1 instead of 2.
  - A `treat_as_map` key field that is a message or repeated field raises
    the new `InvalidKeyFieldError`, a `ValueError` that names the field, so
    `protokit diff` exits 2. 0.16.0 raised `TypeError` (unhashable), and
    `protokit diff` ended in a traceback with exit 1, even on two identical
    files. A key field the element type does not have raises
    `InvalidKeyFieldError` too, with the same message as before, now also
    for a field only one schema declares or inside a subtree only one side
    holds, where 0.16.0 fell back to index paths; `compare()`'s `Raises:`
    lists it. Like the missing field, an unusable key field is refused even
    when the list is empty, wherever the comparison reads the field. A
    message held by one side only that is entirely empty is still reported
    ADDED or REMOVED without its fields being read, so a keyed list inside
    it is not checked, as in 0.16.0.
  - A map field on one side against a repeated field on the other is a
    `CARDINALITY_CHANGED` difference (both labels `LABEL_REPEATED`, which a
    map is on the wire), still with the warning that the values were not
    compared. Against a repeated message field, 0.16.0 reported only the
    warning, so the messages compared equal and `protokit diff` exited 0.
    Against a repeated scalar field, 0.16.0 already reported `TYPE_CHANGED`,
    which stays beside the new difference.
- **BREAKING — a lint rule the profile selected that recorded it did not run
  exits 2** (audit findings V35 and V36). The `extension_unresolved` and
  `custom_annotation_extension_unresolved` runtime warnings now count as an
  incomplete analysis, as `rule_exception`, `unloaded_rule` and
  `all_files_excluded` already did: `protokit lint` exits 2 with
  `error[lint-analysis-incomplete]`, human output ends with an `INCOMPLETE:`
  block naming the rule, `--format sarif` reports
  `"executionSuccessful": false`, and `--format junit` adds an
  `analysis-incomplete` error case. 0.16.0 exited by the findings alone, with
  SARIF `true` and a passing JUnit `clean` case. `schema_version` stays
  `"0.7"`: that version defines `executionSuccessful` by the set
  `protokit._trust` owns, which this widens. The gate follows the rules
  the profile selects, not what `--min-severity` shows, so a selected rule
  that skipped exits 2 even when its findings would have been hidden. A rule
  you do not want is turned off with `--disable-rule`, `disabled_rules` or
  severity `"off"`, which unloads it.
  - `options/field-behavior-consistent`, which the `default` profile and a
    bare `protokit lint` run, records `extension_unresolved` only for a field
    whose options hold `google.api.field_behavior`'s field number (1052)
    while no extension in the compile pool takes that number: a descriptor
    set carrying the annotation without the file that declares it. 0.16.0
    exited 0 on such a set. `--proto` cannot produce one, because `protoc`
    refuses an annotation whose extension it cannot resolve.
  - A `[[tool.protokit.lint.custom_annotation_rules]]` entry whose `option`
    names no extension in the compile pool (misspelled, written in the
    parenthesised `.proto` form, or defined in a file that was not compiled)
    is still skipped, and the run now exits 2. 0.16.0 exited 0 on a schema
    that violates the rule, or 1 when another rule found something. The same
    entry spelled right exits 1 with its findings, as before.
- **A schema that never uses `google.api.field_behavior` records no
  `extension_unresolved` warning** (audit finding V35). 0.16.0 recorded one
  for every such file: stderr printed `protokit lint: warning
  [extension_unresolved]: rule 'options/field-behavior-consistent' skipped on
  file …`, `--statistics` printed `runtime-warnings: 1`, and the JSON, SARIF
  and JUnit reports each carried it. None does now. The exit code is
  unchanged: the rule had nothing to check. One malformed case differs under
  pure-Python: a message field whose options hold a field number protobuf does
  not allow (above 536,870,911) now exits 2, as upb, which cannot parse such a
  set, already did.
- **BREAKING — a descriptor set holding no file is refused** (audit finding
  C13-C1). On an empty file, or a set holding only fields
  `FileDescriptorSet` does not declare (such as the two bytes `10 01`),
  0.16.0 exited 0 with no output, having linted nothing (SARIF
  `executionSuccessful: true`). `protokit lint` now exits 2 with
  `error[lint-bad-input]` naming the first such input, also when other inputs
  hold files. No report is written.
- **BREAKING — a profile name you write that protokit does not know exits 2**
  (audit findings C18-C1 and C18-C2). With `profile = ["default", "typo"]`,
  0.16.0 linted under `default` alone and exited 0 or 1 without naming
  `typo`. With a `custom_annotation_rules` entry configured, `--profile typo`
  ran the custom rules alone and exited by their findings. Each name given
  to `--profile` or in `[tool.protokit.lint] profile` is now checked: one
  that no pack protokit ships and no pack you load declares exits 2 with
  `error[lint-unknown-profile]` naming it, after one
  `info[lint-pack-profiles]:` line per loaded pack, and no report is
  written. `essentials` (the README's profile with no rules yet) and its
  alias `minimal` count as known, as does a built-in pack's profile under
  `--no-builtin-rules`. A selection with no rule at all, such as `essentials`
  alone, still exits 2 with `error[lint-unknown-profile]`, as in 0.16.0.
- **A rule pack's profile names can no longer print a lint line of their
  own** (audit finding C18-C8). When no profile you selected had a rule, lint
  printed each loaded pack's declared profile names raw on its stderr
  `info[lint-pack-profiles]:` lines, so a name holding a newline started a
  line of its own, such as a forged `error[lint-...]:` line. Control
  characters in those names now print as spaces. The 0.16.0 entry "A rule
  pack's finding text can no longer forge a line" named this as the one
  channel a pack writes that was still printed raw.
- **A descriptor set's path can no longer print a lint error line of its
  own** (audit finding E04-X1). When lint could not read, parse or load a
  descriptor set, its `error[lint-bad-input]`, `error[lint-missing-imports]`
  and `error[lint-pool-conflict]` lines printed the path as given, so a path
  holding a newline started a line of its own, such as a forged
  `error[lint-...]:` line, and an ESC byte reached the terminal. Control
  characters in the path now print as spaces. Under pure-Python, a set
  defining a symbol twice also printed protobuf's own `RuntimeWarning` with
  the file name as the set wrote it, so a name holding a newline did the
  same; that warning now becomes the `error[lint-pool-conflict]` line,
  sanitized. Exit codes are unchanged, except as the next entry says.
- **BREAKING — under pure-Python, a descriptor set with a file that defines
  a message, enum, service or top-level extension twice is refused** (found
  while fixing E04-X1). upb refuses such a set, two messages called `Record`
  say, with
  `error[lint-pool-conflict]`. The pure-Python pool only warned and kept the
  second definition, so lint never read the first: 0.16.0 printed protobuf's
  `RuntimeWarning` and exited by the findings, 0 when there were none (2 when
  warnings were errors, as under `-W error::RuntimeWarning`). `protokit lint`
  now raises that warning while it loads descriptor sets, so pure-Python
  exits 2 with `error[lint-pool-conflict]`, as upb does. `protoc` does not
  write such a set. A name that a second file defines again exits 2 as
  before. Under pure-Python the `pool-conflict` line may no longer end with
  protobuf's "Please fix the conflict…" advice. protobuf does not warn about
  two fields of one message, two enum values in one scope, or two extensions
  (with different numbers) declared inside one message that share a name.
  Those sets still load under pure-Python and are refused under upb, as in
  0.16.0.
- **`lint --proto` given one file twice lints it once** (audit finding
  E04-C4). `protokit lint --proto a.proto a.proto` (or `a.proto ./a.proto`)
  reported each finding twice, and `--statistics` and the JSON `summary`
  counted both, so a schema with one warning named twice exited 1 under
  `--max-warnings 1`. Each finding is now reported once, and every count
  (`filtered_count`, the files `--exclude` dropped) counts the file once.

### Changed

- Selector text is parsed when it is registered, so a name outside the path
  grammar (`ignore_fields("foo-bar")`) raises `ValueError`; use a predicate
  selector for a hand-built field name the grammar cannot spell. The bracket
  error now reads "Bracket syntax is not supported in selectors" (it named
  "ignore selectors"), and a malformed `treat_as_map` selector reports the
  grammar error before any conflict with an ignore.
- The path grammar gains an `#N` segment, the name an unknown field will be
  reported under.

### Known issues

- **`treat_as_set` nested more than about 150 levels deep raises
  `RecursionError`.** A message that holds itself through a set field, such
  as `Node { repeated Node children }` with `treat_as_set("children")`, is
  paired one level at a time, and each level's pairing calls the next, so a
  chain about 150 levels deep exceeds Python's default recursion limit, on
  both backends. 0.16.0 compared such chains at any depth, because it
  ignored the nested set policy while pairing. Comparing the same messages
  without `treat_as_set` is not affected, and `sys.setrecursionlimit` raises
  the depth. Scheduled for the differ restructuring release that follows
  0.19.0. Test:
  `tests/message/test_set_comparison.py::TestPairingCarriesConfiguration::test_nested_set_fields_compare_at_any_depth`.

## 0.16.0 — 2026-10-25

> **Upgrade note (0.15.x → 0.16.0).** This release stops a run that recorded
> it could not finish from exiting green. The table lists every change that
> can alter what a pipeline sees on upgrade **without any schema or code
> change on your side**: an exit code that moves, a machine-readable verdict
> that flips, a wire version that bumps, or a Python call that starts raising
> or stops. In most rows the old behaviour was a wrong answer given quietly,
> or a crash reported under the exit code that means "findings". A few rows
> go the other way: an input protokit refused, or reported as different, for
> a reason of its own is now accepted, so exit 2 or 1 can become 0 or 1.
> They are listed because a pipeline that expected the failure sees it change.
> Rows marked *known gap* are a third kind: the new behaviour is itself a
> defect, which the row names with the release scheduled to fix it, and
> which is also listed under Known issues below.
>
> Unlike the 0.15.0 table, this one also lists exit 1 → exit 2 moves. `lint`
> and `diff` document exit 1 as "the tool ran and found something", and
> `compat` as INCOMPATIBLE, so a gate that tells 1 from 2 read each of these
> crashes as a finding. Rows marked *(API)* affect only direct Python callers;
> rows marked *(pure-Python)* apply only under
> `PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python`. Under that runtime, 0.15.1's
> `compat` crashed with exit 1 as soon as the check started, whatever the
> schema (it has its own row), so where another `compat` row says "instead of
> 0", read "instead of that crash" there.
>
> **There is no opt-out.** No flag, environment variable or config key
> restores the old behaviour. A switch that brought back a silent fail-open
> would be a supported way to keep shipping breaks, and it would outlive the
> release that introduced it. The README's
> [upgrade notes](README.md#upgrade-notes-015x--0160) say what to check
> before upgrading.
>
> | Change | What starts happening |
> |---|---|
> | `storage scan\|head\|count --on-error skip\|warn` when a record the scan reaches does not parse | exits 2 instead of 0 (for `count --quiet` with no match, instead of 1); the records that did parse still reach stdout |
> | `compat history\|bisect --proto-file` naming a file absent at the range's NEW endpoint | exits 2 before the walk instead of 0 with `no commits touch …` |
> | `compat` with a rule pack that calls `sys.exit()`, at import, while its `RULES` are read, from a rule, or from an object a rule returns or raises; or whose exception at import, or `sys.exit()` code, calls `sys.exit()` while protokit formats it into the error | exits 2 naming the pack or rule, instead of exiting with the pack's own code (0 for `sys.exit(0)`); in the formatting case 0.15.1 exited with the code the exception's own `sys.exit()` passed (0 for `sys.exit(0)`) and no output, and 1 with a blank stderr line for a `sys.exit()` code |
> | `diff --max-depth` where the limit cuts the comparison short and nothing above the cut differs, identical messages nested deeper than the limit included | exits 2 (`INCOMPLETE`) instead of 0 with `Messages are equal.` |
> | `lint --exclude` matching every input | exits 2 (`error[lint-analysis-incomplete]`) instead of 0 having linted nothing |
> | `lint --rule-pack` whose rules declare `profiles` as a single string or a mapping | exits 2 (`error[lint-rule-pack-load]`) instead of loading the pack (a string used to match profile names as substrings); pass a tuple such as `profiles=("name",)` |
> | `forensics match` with a candidate it cannot measure (a proto2 `required` field absent) | exits 2 after rendering the ranking, instead of 0. A candidate the message merely fails to decode under is still ranked last, and exits 0 as long as another candidate parses |
> | *(pure-Python)* a descriptor set upb refuses to build: a missing import, or a type reference that resolves nowhere, even in a file the command does not use | exits 2, as upb already did. A type reference in a file the command does not use: `lint` (`error[lint-missing-imports]`), `diff`, `storage` and `forensics` instead of 0, `compat` instead of a traceback and 1; in the file that holds the requested type, only `lint` moves, as for a missing import. A missing import: only `lint` moves (`error[lint-missing-imports]` instead of 0); the other commands already refused it with exit 2 |
> | `diff` over proto2 messages whose declared extensions differ | exits 1 instead of 0: the differences were always there and are now reported |
> | `diff` under upb over two proto2 messages, one holding a singular closed-enum extension set to a number its enum does not declare and the other without it | *known gap:* exits 1, reporting the extension with the value `UNKNOWN_0(0)`, where pure-Python exits 0. 0.15.1 exited 0 on both backends because it compared no extension at all. Scheduled for 0.17.0 |
> | `diff` over messages holding a proto2 group or an editions DELIMITED field | the group is compared field by field: identical groups from two descriptor sets compare equal (exit 0 instead of 1), a change is reported at the inner field instead of the whole group, and `--ignore`, float tolerance and presence mode apply inside it. `--filter` on a path inside a group now matches (exit 1 instead of 0 with `Messages are equal.`), `--treat-as-map` keys a repeated group (exit 0 instead of 1 for reordered elements) and, as for a repeated message field, exits 2 when an element lacks the key, two elements share it, or the key is a name no field of the group has (an empty key is still ignored, as for a message field), where 0.15.1 ignored the flag for a group and compared by index (exit 0 for identical messages, 1 for reordered ones), and `--max-depth` counts a group as a level, so a limit that cuts inside one exits 2 instead of 0 or 1 |
> | *(API)* `MessageDifferencer`, `diff_messages`, `proto_match` / `expect_proto`, the hamcrest `equals_proto` matcher and the pytest `proto_matcher` fixture over the same messages | the same verdicts as `diff`, so a matcher that raised `AssertionError` on identical groups from two descriptor pools now passes; field hooks (`register_validate_hook`, `register_compare_hook`, `register_report_hook`) run on each field inside the group instead of once at the group, and `register_message_validate_hook` hooks also run for the group; `MessageDifferencer.treat_as_map` on a repeated group makes `compare()` raise `MissingKeyError` or `DuplicateKeyError` (both `ValueError` subclasses), or `ValueError` for a key that is a name no field of the group has, as it does for a repeated message field, where 0.15.1 returned a result carrying a `treat_as_map configured but field is not a repeated message` warning |
> | *(API)* `proto_match(actual, expected, presence=MessageFieldComparison.EQUAL, as_set="g")`, or `MessageDifferencer` with `MessageFieldComparison.EQUAL` and `treat_as_set("g")`, where `g` is a repeated proto2 group (or editions DELIMITED field) whose elements differ only in presence: a field unset in one, set to its default in the other | *known gap:* passes, where it failed (`- g[0]` and `+ g[0]`). Set pairing compares elements without the caller's presence mode, as it already did for message elements, and groups now reach it. Scheduled for 0.17.0 |
> | *(API)* an extension path, `(pkg.ext)` or `parent.(pkg.ext)`, given to `ignore_fields`, `treat_as_map`, `treat_as_set`, a float overlay (`set_float_comparison(selector=…)`, `.approximately(selector=…)`) or `proto_match(as_set=…)` | is accepted instead of raising `ValueError` (`Expected field name …`); a lone `(pkg.ext)` applies to that extension at any depth. Registrations that conflict through an extension path (a `treat_as_set` and a `treat_as_map` on one extension, two `treat_as_map` keys for it, an ignore of its key) still raise `ValueError`, now naming the conflict |
> | *(API)* `MessageDifferencer.ignore_fields` given a selector the path grammar rejects beside valid ones (`ignore_fields("x", "bad..path")`), the `ValueError` caught and the differencer used again | the rejected call registers none of its selectors, so `x` is still compared. 0.15.1 had already applied the string selectors before the rejected one (`x` was ignored), and kept every string selector of the call, the rejected one included, for its later conflict checks, so a later `treat_as_map("x", key=…)` raised `already ignored`. The call's other rejections (bracket syntax, a conflict with `treat_as_map`, a value that is not a selector) registered nothing in 0.15.1 either, and neither did a rejected `treat_as_map`, `treat_as_set` or float overlay (`set_float_comparison(selector=…)`), each of which takes one selector |
> | `diff --ignore`, `--treat-as-map` or `--filter` given an extension path such as `'(pkg.ext)'` | is accepted, and the comparison decides the exit code (0 or 1), instead of a traceback and 1. `--treat-as-map '(pkg.ext)' KEY` with an `--ignore` path that names the key (`'(pkg.ext).KEY'`, `'parent.(pkg.ext).KEY'`) exits 2 (usage error) instead of that traceback. |
> | `compat` where a declared proto2 extension changes (type, number, removal or addition), or a field inside a proto2 group or an editions DELIMITED field changes | exits 1 (INCOMPATIBLE) instead of 0 at each level that reports the same change to a declared field; a group retargeted to another message type is reported at STRICT. `--ignore '(pkg.ext)'` is accepted, where it exited 2 as an invalid path |
> | `compat` with a rule pack whose field plugin reports on, or raises on, a declared extension or a field inside a group | the plugin is now called for those fields, so with the schema unchanged a run can exit 1 (the plugin's finding) or 2 (its error) instead of 0 |
> | `compat check` and `check_compatibility` under upb, over a schema with both proto3 `optional` fields and oneofs of a single field (measured on a chain of 200 message types; it did not occur on 50) | report `oneof_membership_changed` only where a field's oneof changed. 0.15.1 could read one message's proto3 `optional` fields as another's, so it reported the rule for fields whose oneof had not changed and missed some whose oneof had: such a schema checked against itself could exit 1 (INCOMPATIBLE) instead of 0. How many findings 0.15.1 reported varied from run to run |
> | `compat check --since`, `ci --base`, `bisect` with no `git` on `PATH` | exits 2 instead of 1 (INCOMPATIBLE) |
> | `compat history --range` with an endpoint that starts with `-`, such as `--output=X..HEAD` | exits 2 naming the flag and the value, which never reaches git, instead of 0 with `no commits touch …` |
> | `compat check --against-base` or `compat ci` with no base given, where the branch's upstream has a name that starts with `-`, such as `--fork-point` | exits 2 naming the upstream, instead of letting `git merge-base` read the name as an option and answer HEAD, which compared a breaking change as COMPATIBLE and exited 0 |
> | `compat` with a rule pack whose `RULES` raises while it is read (anything but `AttributeError` / `TypeError`), that raises `KeyboardInterrupt` at import, or whose exception's text cannot be formatted (its `__str__` raises) | exits 2 instead of 1 (INCOMPATIBLE): a traceback when `RULES` raised or the text could not be formatted, `Aborted!` for `KeyboardInterrupt`. Any other exception at import already exited 2 |
> | `diff --max-depth` where the cut leaves some differences visible | exits 2 instead of 1: the differences shown are a lower bound |
> | `diff --ignore`, `--treat-as-map` or `--filter` with a value the path grammar rejects | exits 2 with an `Error:` line instead of a traceback and 1 |
> | *(pure-Python)* `lint`, `forensics`, `storage --desc` over a descriptor set the runtime refuses while loading it (an unreadable field default, an out-of-range `public_dependency`, a `oneof_index` past the last oneof, or a negative one that, counted from the end, names no declared oneof) or cannot parse (a non-UTF-8 string, very deep nesting) | exits 2 with an error (`lint`: `error[lint-pool-conflict]` or `error[lint-bad-input]`) instead of a traceback and 1. A set the runtime loads and then fails on at first use still ends in a traceback and 1, as in 0.15.1 (Known issues) |
> | a descriptor set declaring an extension whose type is a map entry (protobuf has no map extensions: only a hand-written set, or a `.proto` that sets `map_entry` by hand and is compiled by `protoc` 3.21 or protoxy, has one) | every command that loads it exits 2 naming the extension (`lint`: `error[lint-bad-input]`), instead of answering: under upb `diff`, `storage count`, `forensics match`, `compat check` and `lint` exited 0; under pure-Python `lint` exited 0, `compat` crashed with a traceback and 1, and `diff`, `storage count` and `forensics match` crashed the same way: for a repeated extension, over a payload that sets it (they answered, exit 0, over one that does not), and for a singular one over every payload (`map_entry set on non-repeated field`) |
> | a descriptor set containing a string that is not UTF-8 (a file name, a comment, any string field), under upb | every command that loads it (`lint`, `compat`, `diff`, `storage`, `forensics`) exits 2 (`lint`: `error[lint-bad-input]`) instead of accepting the set with 0; for a non-UTF-8 file name `lint` crashed with a traceback and 1 instead. The pure-Python runtime already refused such a set. One shape is still accepted under upb: a string written twice on the wire, with an invalid first copy and a valid last one |
> | *(pure-Python)* `compat` over a schema loaded from a descriptor set or `.proto`, and `forensics match` / `drift` where they read a schema's reserved ranges or names (for example, some rankings of several candidates) | runs, instead of crashing with `Descriptor does not contain serialization` and 1; that crash no longer decides the exit code. Other pure-Python crashes are not covered by this row (Known issues) |
> | *(pure-Python)* a message payload nested past Python's recursion limit (a few hundred levels at the default limit), or carrying a string that is not UTF-8 (proto2 or proto3) | `diff` exits 2 on the deep nesting instead of a traceback and 1 (a non-UTF-8 string already exited 2); `forensics match` ranks the candidate `decode_error` instead of crashing; `storage` counts the record as a fault under `--on-error` instead of crashing with 1. A message pure-Python parses but is nested too deep to print still ends `storage scan` (human or JSON) with `failed to render record` and exit 2 under every `--on-error` mode, as in 0.15.1. Nesting between upb's limit of 100 levels and Python's recursion limit still differs by runtime, as it did in 0.15.1: upb refuses the payload (exit 2) and pure-Python reads it |
> | *(pure-Python)* `diff`, `storage scan`, `storage count` or `forensics match` over a payload that holds a repeated message-typed extension whose element type the message reaches through no declared field | parses the payload and answers as under upb (identical payloads: `diff` exits 0, `storage count` prints the count, `forensics match` ranks the candidate), instead of an `AttributeError` traceback and exit 1 |
> | any command given an editions schema while the installed `protobuf` is 4.25 | exits 2 naming the file and the installed protobuf (`lint`: `error[lint-bad-input]` for a descriptor set; for `--proto`, `error[lint-compile-failed]`, after a `diagnostic[unexpected]` line naming the refusal or, where the compiler rejects `edition` itself as `protoc` 3.21 does, after the compiler's error), instead of answering from a schema with every feature read as unset: for example `diff` exiting 0 with `Messages are equal.` over payloads that differ inside a `DELIMITED` field. protobuf 5.26 and later are unaffected |
> | a message payload carrying a proto2 string that is not UTF-8 (or an editions string with UTF-8 validation off), at any depth, under upb | `diff` exits 2 on binary input instead of comparing the raw bytes (exit 0 or 1); `storage` counts the record as a fault under `--on-error` (`count` exits 2 instead of 0 with the record counted), and `to_parquet` raises `IncompleteScanError` instead of a raw `ValueError` from the Arrow converter; `forensics match` ranks the candidate `decode_error` instead of `clean`, and exits 2 when no candidate parses. Under pure-Python, `diff` already exited 2 for such a payload; `storage` and `forensics match` crashed with exit 1 (the row above), and `to_parquet` raised a raw `UnicodeDecodeError`. A payload whose bad string the parse does not keep is still accepted under upb, as in 0.15.1, where pure-Python refuses it; among them a singular string, or a nested message or group holding one, written twice with a valid last copy; a oneof switched from the string to another member; a map key repeated with a valid last value; a map entry upb keeps as unknown fields because its closed-enum value is undeclared |
> | `diff --format json` | `schema_version` `"0.1"` → `"0.2"`; `equal` is `false` for a truncated comparison or one carrying an error diagnostic; new keys `complete`, `truncated_paths` and per-difference `annotations` |
> | `compat check\|ci\|history --format json` over a check that raised an error diagnostic but found nothing | `compatible` is `false` instead of `true`; every compat payload gains `complete`. The exit code was already 2 |
> | `lint --format json` / `--format sarif` | `schema_version` / `lint_schema_version` `"0.6"` → `"0.7"`; SARIF `executionSuccessful` is `false` for a run where a rule raised or was never loaded, instead of `true` |
> | `lint --format junit` for a run where a rule raised or was never loaded | one `analysis-incomplete` `<error>` testcase per rule instead of a passing `clean` testcase |
> | `compat history --format junit` for a walk error no commit entry carries | a trailing `…-walk` suite with an `<error>` testcase, instead of dropping the error. The exit code was already 2 |
> | `diff --format junit` for a truncated comparison | an `<error>` testcase, and no `messages-equal` testcase, instead of a passing suite |
> | human output of `compat`, `history`, `bisect`, `diff` and `lint` on a run that did not complete | `INCOMPLETE` and its reasons instead of `COMPATIBLE`, `OK`, `no break found` or `Messages are equal.`; `lint`, which printed nothing, prints an `INCOMPLETE:` block. The exit codes were already 2, except for the `diff --max-depth` cases in the rows above. Two runs that found something print no `INCOMPLETE`: `compat check` still prints `INCOMPATIBLE`, with the reasons listed above it, and `diff` lists the differences it found, then the reasons under `Not trustworthy — there may be more differences:`. A diff result with no differences but an error diagnostic (the differ adds one only for a hook registered through the Python API; the `diff` command registers none) prints no `INCOMPLETE` either: it prints `No differences found, but the comparison is not trustworthy:`, as in 0.15.1. `diff` prints `INCOMPLETE` only when nothing above a `--max-depth` cut differs and there is no error diagnostic |
> | *(API)* a `str`, `bytes`, `bytearray` or mapping passed to a collection field of a public frozen record, or a value that is not a collection at all (`None`, a number) | raises `TypeError` naming the field, instead of being split into characters or keys, or, in most records, stored as given |
> | *(API)* a list of key/value pairs for `LintFinding.params`, `LintProfile.rule_severity_overrides`, or the multi-kind `LintRuleSpec.severity` / `message_template` | raises `TypeError`; pass a dict |
> | *(API)* `Diagnostic`, `CommitDiagnostic` or `LintCompileDiagnostic` with a `level` other than `"info"`, `"warning"` or `"error"`; a `BisectReport` with only one of `breaking_commit` / `breaking_findings` | raises `ValueError` |
> | *(API)* appending to a collection field after construction (`report.findings.append(…)`) | raises `AttributeError`: the field is a tuple, not the caller's list |
> | *(API)* `get_option_value` on a schema loaded from a descriptor set | returns the option's value where it returned `None`, also when a different option on the element is malformed; an option whose own bytes do not parse, or that holds a string that is not UTF-8, raises `DecodeError` naming it |
> | *(API)* `get_option_value` on a proto2 string option (or a message option holding one) that is not UTF-8, under upb, read from descriptors in the default pool | raises `DecodeError` naming the option instead of returning `bytes` |
> | *(API)* `get_option_value` on a closed-enum custom option holding a number its enum does not declare, under upb, read from descriptors in the default pool (generated code) | returns `None`, as pure-Python already did, instead of `0` |
> | *(API)* `get_option_value` with an option path holding a NUL character (`"pkg.opt\x00x"`), under upb, read from descriptors in the default pool | returns `None`, as pure-Python already did, instead of the value of the option named before the NUL |
> | *(API)* `get_option_value` on a custom option whose extension is typed as a map entry, in a pool you built yourself (protokit's loaders now refuse such a schema, as a row above says) | for a repeated extension, raises `DecodeError` naming the option instead of returning `None`, and an element that does not carry the option still reads `None`. A singular one is not checked (Known issues): under upb an element carrying it returns the entry message, and under pure-Python every element raises protobuf's own `ValueError` (`map_entry set on non-repeated field`), where 0.15.1 returned `None` |
> | `lint` custom annotation rules and option-reading rules (`field_behavior`) on an element where another option's bytes do not parse, or hold a string the runtime rejects as not UTF-8 (a proto3 one, or any one under pure-Python) | the rule runs, and the run exits 0 or 1 by its findings, instead of failing with `rule_exception` and exit 2 |
> | *(pure-Python)* `lint` custom annotation rules and `options/field-behavior-consistent` on an element that carries a repeated message-typed option (the shape of `(google.api.resource_definition)`), every byte well formed | the rule runs, and the run exits 0 or 1 by its findings, instead of failing with `rule_exception` and exit 2; `options/field-behavior-consistent` on an element carrying a message-set valued option exits by its findings instead of a `NameError` traceback and 1 |
> | `lint` (its `options/field-behavior-consistent` rule, in the `default` profile) over a descriptor set that declares `google.api.field_behavior` as an extension of a message other than `google.protobuf.FieldOptions` (only a hand-written set does; googleapis declares it on `FieldOptions`) | the rule fails with `rule_exception` naming the message the extension extends, and the run is `INCOMPLETE` (exit 2), instead of passing with exit 0, on both backends |
> | `lint` custom annotation rules on a proto2 string option (or a message option holding one) that is not UTF-8, under upb | the rule fails with `rule_exception` and the run is `INCOMPLETE` (exit 2), instead of passing or comparing the bytes; pure-Python already did this |
> | `lint` custom annotation rules on a closed-enum option holding a number its enum does not declare, under upb | the option reads as absent (`custom-annotation-absent`, exit 1 at error severity), as under pure-Python, instead of reading as the value `0`: no finding when `allowed_values` names that value, `custom-annotation-value-mismatch` otherwise |
> | `lint` with a custom annotation rule whose `option` names an extension of an ordinary message, not of an options type, over a descriptor set that does not include `google/protobuf/descriptor.proto` | exits 2 (a `rule_exception` warning naming the extension and the type it extends, then `error[lint-analysis-incomplete]`) instead of 0 with no finding and no warning. With `descriptor.proto` in the set it already exited 2 |
> | `lint` over a descriptor set that lists a file before one it imports, or over several sets passed with the importing one first | under upb, lints the files (exit 0 or 1) instead of exiting 2 with `error[lint-missing-imports]`; pure-Python already linted them. An import cycle, a file that imports itself included, exits 2 with `error[lint-pool-conflict]` naming the cycle, instead of `error[lint-missing-imports]` under upb and a `RecursionError` traceback and 1 under pure-Python |
> | `lint --proto` given a file through a path that steps back out of an include with `..` (`proto/a/../b/bad.proto` with `-I proto`) | lints that file (exit 0 or 1) instead of skipping it and exiting 0 on the other files alone |
> | `lint --proto` given a file the compiler emits under a name lint did not predict (under protoc, a `-I VIRTUAL=DIR` mapping; under either compiler, an absolute file path whose include is written with a doubled leading slash, `-I //abs/dir`) | exits 2 (`error[lint-compile-failed]`, after a `not linted:` line naming the file) instead of skipping it and exiting 0. This holds when nothing else in the compile takes the name lint predicted; when another input's compile emits a file under that name, the run still lints that file in place of the named one and exits by the other files' findings, as in 0.15.1 (Known issues) |
> | `storage scan\|head\|count` (human or JSON) when reading the data file fails partway (an I/O error from a failing disk or a dropped mount), or when closing it fails after the last record | exits 2 with `Error: cannot read <file>: …` instead of a traceback and 1, under every `--on-error` mode; the records read before the error still reach stdout, `count` still prints its partial count, and `count --quiet` exits 2 instead of 1 ("zero matches") even after a match. `--format parquet` already exited 2 |
> | `storage head -n 0`, which reads no record, when closing the data file fails | exits 0 with no error on stderr (`--on-error warn` prints only its `matched 0 records, 0 faults` summary), instead of a traceback and 1 |
> | *(API, pure-Python)* the storage fidelity probe on a proto2 message missing a required field | reports `None` ("cannot measure") instead of a byte delta (`0` when the message held no unknown fields, their size otherwise) |
> | *(API)* `check_compatibility` under upb, given a pool built with `AddSerializedFile` in which a field's options hold an `uninterpreted_option` with required fields unset (no protokit loader accepts such a file) | returns its report instead of raising `EncodeError` |

### Known issues

Open defects this release ships with, each with the release scheduled to fix
it. The unknown-field and `extension_unresolved` cases U8 names below, and
the *Still open* paragraph under Security, are not repeated here. Where an
entry names a test, that test is a strict expected failure: it passes while
the defect is there and fails once it is fixed, so the fix has to revisit the
entry.

- **`lint --proto` can lint another file in place of one it was given**
  (audit finding C06-X1). Given an absolute file path, or an include,
  written with two leading slashes (`//abs/dir`), lint predicts the file's
  name wrongly. When another input's compile emits a file under the
  predicted name, lint lints that file instead and exits by the other files'
  findings, 0 in the measured case, with `--max-warnings 0` and every
  `--format` agreeing. Under `protoc`, an include mapping (`-I VIRTUAL=DIR`)
  does the same. A named file shadowed by a same-named file earlier on the
  include path is not detected either. The `//` case behaved the same way in
  0.15.1. Scheduled for 0.18.0. Test:
  `tests/schema/test_audit_u14_compile_pins.py::test_c06_x1_double_slash_must_not_lint_a_different_file`.
- **A `features`-only change passes `compat`** (C05-C1). Changing an edition
  2023 field's `features`, such as `utf8_validation` from `NONE` to `VERIFY`,
  is reported by no rule at any level: `compat check --level strict` prints
  `COMPATIBLE` and exits 0, although under upb the new schema refuses bytes
  the old one reads. `repeated_field_encoding`, `json_format` and a file-level
  `features` change pass the same way. `options_changed` leaves `features` out
  of the option bytes it compares on purpose, and no rule replaces it yet.
  0.15.1 behaved the same way under upb. Scheduled for 0.18.0. No strict
  test: what the fix should report is not designed yet;
  `tests/core/test_extensions_default_pool.py` asserts today's answer and
  names C05-C1.
- **Three schema shapes still crash the pure-Python runtime** (C02-C1,
  C02-C3). Each ends in a traceback and exit 1, not a typed error and exit
  2, as in 0.15.1: an edition later than the runtime implements (edition
  2024 on protobuf 5.27: the set loads, and its first use raises
  `TypeError`); a field named `DESCRIPTOR`, in `diff --desc`, `forensics
  match`, `forensics drift` and `storage count`; and a valid chain of
  several hundred nested message types, on both runtimes, the first time a
  command builds its class. Under upb, the default runtime, a field named
  `DESCRIPTOR` also ends `diff --desc` in a traceback and exit 1, as in
  0.15.1. The field name is scheduled for 0.19.0, the other two after it.
  The `DESCRIPTOR` test covers the three commands other than `diff`, under
  pure-Python. Tests:
  `tests/core/test_audit_c_pools_pins.py::test_c02_c1_an_edition_later_than_the_runtime_implements_is_refused_at_load`,
  `::test_c02_c3_get_message_class_on_a_valid_deep_chain_builds_or_refuses_typed`
  and
  `tests/core/test_audit_c_field_name_pins.py::test_c02_c3_a_type_with_a_field_named_descriptor_runs_or_is_refused`.
- **Three descriptor sets still end the process under upb.** A set holding a
  repeated `string` field with a default: a `get_option_value` call on it
  ends the interpreter (exit 139) once protobuf's default pool declares an
  extension of `FieldOptions`, where 0.15.1 returned `None`; a `forensics
  match` ranking that reaches its tie-break, `forensics drift`, `lint` and
  `compat check` end it as they did in 0.15.1. A set with a negative
  `oneof_index` ends it inside protobuf's own `pool.Add` (`diff` and `lint`
  measured), as in 0.15.1 (C02-C4b); pure-Python loads that set when the
  index, counted from the end, names a declared oneof, and refuses it with
  exit 2 otherwise. A set with a map field whose entry numbers its `value`
  other than 2 ends it in `diff` with `--json` input, as in 0.15.1
  (C02-C4b); over binary input upb misreads such a map instead, and can
  report payloads that differ as equal and exit 0, as in 0.15.1, where
  pure-Python compares them. Every
  crash in this entry is scheduled after 0.19.0. No test: a strict expected
  failure runs inside the test process, which these crashes end, and no pin
  runs them in a child process yet.
- **Two pack loaders still let a pack decide the exit code.** A `lint
  --rule-pack` whose `RULES` calls `sys.exit(0)` while lint reads it ends
  the run with exit 0 and no output, findings or not; scheduled for 0.17.0.
  A `--formatter-module` pack whose exception at import exits while protokit
  formats it ends `compat` or `diff` with exit 0 and no output, the case the
  compat rule-pack loader now closes (C12-C1); scheduled for 0.19.0. Both
  behaved the same way in 0.15.1. Tests:
  `tests/schema/lint/test_audit_v_lint_pins.py::test_rule_pack_exiting_while_rules_are_read_exits_2_naming_the_pack`
  and
  `tests/formatters/test_audit_v_formatter_pins.py::test_formatter_twin_a_pack_exception_cannot_decide_the_exit_while_it_is_formatted`.
- **Under pure-Python, a custom annotation rule on a sub-field path can
  check the wrong option** (the lint side of C02-C2). When a
  `custom_annotation_rules` entry's `option` is a path into a message-typed
  option, such as `pkg.rules.max`, and the schema also declares an option
  named `pkg.max`, pure-Python `lint` checks `(pkg.max)` instead: it reports
  the elements that lack `(pkg.max)` and exits by those findings. upb does
  not resolve the path and skips the rule. 0.15.1 behaved the same way.
  `get_option_value` reads such a path correctly on both runtimes. Scheduled
  for 0.17.0. Test:
  `tests/schema/lint/test_audit_v_lint_pins.py::test_c02_c2_sub_field_option_does_not_answer_from_the_sibling_extension`.
- **Under upb, a closed-enum extension holding a number its enum does not
  declare reads as set, with the value 0.** `diff` reports it as
  `UNKNOWN_0(0)` and exits 1 where pure-Python exits 0 (a *known gap* row in
  the table; scheduled for 0.17.0), and `storage scan --format json` fails to
  render the record or prints the enum's name for 0 where it declares one, as
  in 0.15.1 (scheduled for 0.19.0). Test:
  `tests/message/test_audit_u8_differ_pins.py::TestClosedEnumExtensionWithAnUndeclaredNumber::test_extension_holding_an_undeclared_number_compares_equal`.
- **`treat_as_set` drops the caller's presence mode** (C08-C2, and C08-C2b
  through a proto2 group, which is new in this release). Under
  `MessageFieldComparison.EQUAL`, set pairing compares elements in the
  default mode, so an element whose field is unset pairs with one whose field
  is set to its default (a *known gap* row in the table). Scheduled for
  0.17.0. Test:
  `tests/message/test_audit_u8_differ_pins.py::TestC08C2TreatAsSetDropsStrictPresence::test_strict_presence_must_survive_set_pairing`.
- **A string default that is not UTF-8 splits the runtimes.**
  `optional string s = 1 [default = "\377"]` compiles with `protoc`; upb
  builds the schema and reads its records, and pure-Python refuses it at
  compile with exit 2, as in 0.15.1. Scheduled for 0.18.0. No test: whether
  the fix should refuse such a schema on both runtimes or read it on both is
  not decided.
- **On protobuf 4.25 under upb, an editions file in a pool you build
  yourself is not checked for strings that are not UTF-8.** That runtime does
  not implement editions and reports such a file as proto3, so the string
  check reads none of its strings. protokit's own loaders refuse an editions
  file on 4.25, so only a pool passed to the Python API can hold one.
  Scheduled after 0.19.0. No test: only protobuf 4.25 with a hand-built
  editions pool reaches it, and no CI cell builds one yet.
- **A pool you build yourself is not checked for an extension typed as a map
  entry.** protokit's loaders refuse such a schema (see the upgrade table);
  a pool built by hand and passed to the Python API is used as it is.
  `get_option_value` refuses only a repeated one by name. A singular one
  reads as the entry message under upb, on an element that carries it; under
  pure-Python protobuf raises its own `ValueError` (`map_entry set on
  non-repeated field`) on every element. Scheduled after 0.19.0. No test:
  whether the API should refuse such a pool or read it is not decided.
- **A singular field typed as a map entry passes every loader** (E03-C1). A
  descriptor set can declare a field that is neither repeated nor an
  extension and whose type is a map entry, which protobuf does not allow,
  and protokit's loaders accept it. Under upb the parse drops the field:
  `diff --desc` prints `Messages are equal.` and exits 0 over payloads that
  differ in it, and `storage scan` leaves it out. Under pure-Python,
  building the message class raises protobuf's own `ValueError` (`map_entry
  set on non-repeated field`), and those commands end in a traceback and
  exit 1. 0.15.1 behaved the same way. Scheduled after 0.19.0. Test:
  `tests/core/test_audit_c_pools_pins.py::test_e03_c1_a_singular_field_typed_as_a_map_entry_is_refused_or_read`.
- **`compat history` and `bisect` do not check `--type` or
  `--compat-rule-pack` on a range that never touches the schema** (the rest
  of U15-1; cycle-1 R21-C2). When no commit in the range touches
  `--proto-file`, both print `no commits touch …` and exit 0 without
  resolving `--type` or importing `--compat-rule-pack`, so a type that does
  not exist or a rule pack that is not installed passes every push that
  leaves the schema alone and exits 2 only on the push that changes it.
  `check --since` over the same range exits 2 naming the value. The same on
  both runtimes, and in 0.15.1. Scheduled for 0.18.0. Test:
  `tests/schema/test_audit_u15_cli_exit_pins.py::test_u15_1_residual_empty_range_still_validates_type_and_rule_pack`.
- **`check_compatibility` alternating among more than four schema pairs
  re-reads a schema file on every switch.** It reads messages through a
  cache of whole-file indexes that holds the eight most recent descriptor
  pools; a process that compares five or more old/new pairs in turn misses
  it each time, and each check then costs about as much as a first one:
  about 9 ms instead of under 0.1 ms on a 2,000-message file under upb, and
  about 0.5 s under pure-Python. Comparing the same pair again, or walking
  `compat history` and `bisect`, is unaffected. The bound also caps what a
  history walk keeps alive, and upb's pools cannot be referenced weakly, so
  a cache that holds no pool alive is scheduled for 0.17.0. No test: this is
  a cost, not a wrong answer.
- **Other open defects, each pinned by a strict expected failure.** Each ID
  below has one in `tests/` named after it (the ones with no ID, after what
  they test), so the fix that closes one must also update this note.
  - Scheduled for 0.17.0: V5, V8, V12, V13, V18, V28, V35, V36, U8-2, U8-3,
    U8-4, U8-5, C10-C4, C13-C2, C19-C1 (R12-C1), C19-C1b, R05-X1.
  - Scheduled for 0.18.0: V20, V21, V22, V29 (R21-C4), V30 (R20-C3), V39,
    U9-1, U9-2, U9-3, U14-1, U14-2, U14-3, U14-4, U14-5, U14-6, U14-7,
    U14-8, U15-5, U20-1, U20-2, C06-C2, C07-C1, C07-C3, C11-C3, C11-C5,
    C15-T1, C15-T2, R11-C2, R14-C2b, R16-C1, R20-C1, R20-C2, R20-C4, R25-C3.
    With no ID: a schema's files are parsed through protobuf's default pool,
    so what protokit reads from them depends on the extensions the process
    registered there first; and the bundled compiler cannot resolve a
    two-hop `import public` chain that `protoc` compiles, and its parse
    error's message is lost when there is no `protoc` to fall back to.
  - Scheduled for 0.19.0: V2, V15 (R08-X2), V16 (R08-C1, R27-X1), V17, V32
    (R24-C1), C01-C5, C02-C7, C02-X1, C04-X5, C10-C1b, C10-C5, C14-C1,
    C14-C3, C17-C6, C21-C3, C21-X1. With no ID: the rest of the field-name
    family, a field or nested type named `Extensions`, `HasExtension` or
    `HasField`, or whose name starts with an underscore.

  The pinned defects scheduled after 0.19.0 have entries of their own above.

### Security

- **A crashed lint rule no longer reads as a pass in JUnit or SARIF, and
  `lint --exclude` can no longer turn the gate off.** *This continues the
  0.15.1 `Security` entry (audit findings V31 and V33) and has the same
  provenance: an internal audit, not a user report. No exploitation is known,
  and no advisory is published, for the reasons given there.* 0.15.1 closed V31
  at `SchemaChecker.ignore`, which every entry path reaches, and that fix
  stands. It closed V33 at the `lint` exit code only, and two surfaces of the
  same failure stayed open:

  - **The report of a crashed-rule run still said it passed.** Under 0.15.1,
    `lint` exited 2 when a rule raised, but `--format junit` emitted a suite
    with `failures="0" errors="0"` and a passing `clean` testcase, and
    `--format sarif` emitted `"executionSuccessful": true`. A CI dashboard or
    code-scanning upload that reads the report rather than the exit code still
    showed green. Both formats now report the failure (U7, below).
  - **`lint --exclude` matching every input exited 0 having linted nothing.**
    0.15.1 listed this as a known residual. It now exits 2 with
    `error[lint-analysis-incomplete]` (U8, below).

  The fix no longer lives at each call site. Every command's exit gate, and
  every built-in renderer that states a success verdict, consults one
  predicate, `protokit._trust`, and a guard test fails when a command's code
  never consults it. The other commands that exited 0 on an incomplete run are
  listed under U8 and in the upgrade table above.

  *Still open.* Two lint runtime-warning categories that also mean a rule did
  not run, `extension_unresolved` and `custom_annotation_extension_unresolved`,
  do not gate the exit code; the first fires on nearly every run whose inputs
  lack `google/api/field_behavior.proto`, and gating it waits on a rule
  redesign. A rule pack runs in-process, so a pack that calls `os._exit`
  still ends the process with its own exit code; no Python-level guard can
  see it.

### Fixed — BREAKING (U3: comparison completeness)

- **The differ now reports differences in declared proto2 extensions.**
  Previously it could not see a declared extension by any route, so two
  messages differing only in an extension value compared **equal**, and an
  added or removed message reported none of the extensions it carried
  (audit finding V19). Extensions appear under a parenthesised,
  fully-qualified path segment — `(pkg.ext)` — the spelling proto uses for
  custom options, so an extension can never be confused with a declared
  field of the same short name. An extension follows the same presence
  mode as a declared field: under the default EQUIVALENT mode, a scalar
  extension set to its default, or an empty message extension, on one side
  and unset on the other collapses, while a message extension with a
  sub-field set, even to its default, is reported field by field, as a
  declared message field is. This holds also when the two messages come
  from different descriptor pools that both declare it, and `treat_as_map`
  accepts the parenthesised selector with the same global-name /
  scoped-path rule as `--ignore`. The comparison's own reads change neither
  message (audit finding E06-C1; a hook you register is handed the messages
  themselves): as first written, under upb, reading a repeated extension
  that only the other side held gave the message an empty one, so it no
  longer equalled an untouched copy, and a later comparison of it could miss
  an added element or an empty but present message.

  *Upgrade impact:* a pipeline gating on `protokit diff` over proto2 messages
  that carry extensions may start reporting differences it previously passed
  over. Those differences were always there; the tool could not see them. Use
  `--ignore` on the parenthesised path to suppress a specific extension:
  `--ignore '(pkg.ext)'` suppresses it everywhere, `--ignore 'parent.(pkg.ext)'`
  at one location. `FieldPath.parse` accepts the parenthesised segment, so
  `ignore_fields`, `treat_as_map`, `treat_as_set`, `--filter` and
  `DiffResult.filter` accept it too (ignore selectors still take no bracket
  suffix, as before).

- **The differ compares groups by content** (audit findings R13-C2,
  R13-X7). A proto2 group or an editions DELIMITED field was compared as one
  opaque value: a change was reported at the group rather than the field that
  changed, `ignore_fields`, float tolerance and presence mode never applied
  inside it, and identical groups from two descriptor sets (`--left-desc` /
  `--right-desc`, or separate pools) compared unequal. Groups are now walked
  like message fields, including group-typed extensions, repeated groups
  under `treat_as_map` / `treat_as_set`, and `--max-depth` truncation. The
  change reaches every caller of `MessageDifferencer`, including
  `proto_match` / `expect_proto` and the pytest `proto_matcher` fixture, and
  differ hooks now see a group's inner fields as they do a message's. With
  `pytest_addoption` imported beside `pytest_assertrepr_compare` in
  `conftest.py`, a failing pytest `==` on such messages now lists the inner
  fields that differ (the README's one-name import still gives pytest's own
  output and a warning, as in 0.15.1); whether it fails is still decided by
  protobuf equality. A field
  that is a group on one side and a message on the other is still reported
  as one `TYPE_CHANGED`.

- **An extension selector means one thing in every differ policy** (audit
  findings R10-C1, R13-X5). Extension selectors are new in this release:
  0.15.1 raised `ValueError` for any `(pkg.ext)` path. As first written here,
  `ignore_fields("(pkg.ext)")` and `treat_as_map("(pkg.ext)", …)` applied a
  lone parenthesised name at any depth, but `treat_as_set`, float overlays
  and the `FieldSelector` form of `ignore_fields` matched it only at the top
  level. So a global tolerance
  with an EXACT overlay on `(pkg.ext)` still compared a nested
  `inner.(pkg.ext)` approximately, and reported a real change as equal. All
  of them now apply the lone name at any depth; `parent.(pkg.ext)` stays
  scoped, and overlapping float overlays still apply the first one
  registered. The registration checks use the same rule, so a `treat_as_set`
  and a `treat_as_map` that meet through the extension spelling, two
  `treat_as_map` calls that meet there with different keys, or an ignore of
  a keyed extension or its key at a deeper path, raise `ValueError`; a
  path-form `FieldSelector` naming an extension, brackets or not, is checked
  like its string. The same deeper-path check for a plain name
  (`container.items.id` under `treat_as_map("items", key="id")`) is still
  missing; it is scheduled for 0.17.0.

- **One malformed custom option no longer hides the others** (audit finding
  R01-C1). Reading a custom option re-read the element's whole options
  message, so a different option whose bytes did not parse, or held a
  string the runtime rejects as not UTF-8 (a proto3 one, or any one under
  pure-Python), made every option on that element unreadable:
  `get_option_value` raised `DecodeError` and lint rules on it failed with
  `rule_exception`. (The `DecodeError` came from this release's own fix for
  schemas loaded from a descriptor set, where 0.15.1 returned `None` for
  every option; the lint failure was in 0.15.1 too.) When the whole read
  fails, the requested option's own
  records are now read on their own. A framing error anywhere still
  raises rather than returning part of a repeated option. An option nested
  deeper than the parser reads is one whose bytes do not parse: under
  pure-Python that parse raises `RecursionError`, which is now handled as
  the other parse failures are, so there the option beside it reads and the
  deep one raises `DecodeError` naming it. A string option
  that is not UTF-8 now raises `DecodeError` naming the option on both
  backends; under upb a proto2 one used to come back as `bytes`. One case
  still differs: a singular string option written twice on the wire, the
  first copy not UTF-8, reads as its last value under upb and raises under
  pure-Python, because the check reads the parsed value (the payload checks
  in the next entry have the same limit).

- **A proto2 string that is not UTF-8 gets the same verdict on both
  backends** (audit findings R01-C2, R24-C2, R28-C2). upb does not check
  UTF-8 in a proto2 string, or in an editions string with validation off,
  and hands the field back as `bytes`; pure-Python rejects the payload
  while parsing. Under upb, `diff` compared those bytes, a storage scan
  yielded the record (and `to_parquet` then failed with a raw Arrow
  error), and `forensics match` ranked the candidate a clean fit. Each of
  them now walks a parsed payload for such a string, at any depth (nested
  messages, groups, repeated fields, map keys and values, extensions), and
  reports it as its own decode fault. The walk reads only fields that can
  hold one, so proto3 schemas and types without strings cost next to
  nothing. For a proto2 type with string fields the walk runs in Python and
  reads each of them in every message a record holds, set or not. Measured
  with `storage count` under upb, a record took about 1.6 times as long as
  in 0.15.1 for a flat message with four string fields, about 12 times for
  10,000 small messages with one string field each, and about 55 times for
  10,000 messages of a type declaring ten string fields, one of them set;
  under pure-Python, whose parse is slower, at most about 1.6 times in the
  same shapes. A walk that reads only the string fields a message sets is
  scheduled for 0.17.0.
  Payloads whose non-UTF-8 string the parse does not keep still differ.
  Among them: a singular string written twice on the wire, the first copy
  not UTF-8 and the last one valid; a nested message or group written twice
  whose last copy holds a valid string; a oneof switched from such a string
  to another member; a map key repeated with a valid last value; and a map
  entry whose closed-enum value its enum does not declare, which upb keeps
  as unknown fields. Each is accepted under upb, where pure-Python refuses
  it, because the walk reads the parsed message. The descriptor-set check
  has the same limit.

- **That string check asks each field, and reports only what a record sets**
  (audit findings C02-C4a, C01-C1, C01-C3). As first written, it learned a
  file's syntax by re-reading the file's serialized form through protobuf's
  default pool, and it reported a planned field whether or not the record
  set it. Three inputs 0.15.1 read went wrong with it. Under upb, a
  descriptor set holding a repeated `string` field with a default made
  `storage count`, `scan` and `head`, `diff` and a one-candidate
  `forensics match` end the interpreter (exit 139). On both backends, an
  extension registered in the default pool at one of the schema's option
  numbers, with another type, made a scan, `diff` and a one-candidate
  `forensics match` raise `DecodeError` on a valid record. And under upb, a
  schema whose string default is not UTF-8 made every record that left the
  field unset a fault. All three read as in 0.15.1 again. A string field now
  answers for itself: on protobuf 5.26 and later through its own
  `utf8_validation` feature, on 4.25 through its file's syntax, read once per
  file with that runtime's deprecation warning hushed, one thread at a time.
  So a map's key and value answer as fields of the file that declares the map
  entry: under upb, a proto3 message whose map entry type a proto2 file
  declares now faults on a key or value that is not UTF-8, as it already did
  under pure-Python (only a hand-built set has that shape). Not changed: the
  default-pool case holds for a schema loaded before the other registration
  (loaded after it, the loaders refuse the set, as in 0.15.1); the check
  still asks whether a field is a map through options read with the default
  pool; and on the repeated-string set, some other commands still end the
  process (Known issues).

- **A field named after a method or private attribute of the message class no
  longer breaks the reads this release added** (audit findings C01-C4,
  C04-X5, C04-2, C17-C6b). The string check above, the extension comparison in
  `compare` and `diff`, and the fidelity measurement in `forensics match` call
  methods on a message, and a field of the same name hides the method on the
  instance. Under pure-Python, a storage scan or `forensics match` of a type
  with a message field named after one of the class's own underscore
  attributes (`_Modified` and `__str__` among them) raised from the string
  check. Under upb, on a type with an extension range, `compare` and `diff`
  raised `TypeError` for a field named `ListFields`, and, once an extension
  was set, for a field named `Extensions` or `HasExtension` even when it was
  ignored; in a generated class, a nested type of one of those names did the
  same, and one named `HasField` or `ListFields` made a storage scan raise on
  every record. A two-candidate `forensics match` with a field named
  `IsInitialized` ended in a traceback. Each reads the method from the class
  now, and each case measured answers as 0.15.1 did, with the extension
  differences 0.15.1 did not compare now reported. This is not support for
  such names, which still fail elsewhere as they did in 0.15.1: under
  pure-Python a field named
  `ListFields` is misread unless it is ignored, `diff` fails on an
  underscore-named field, and a field named `Extensions` reads as the
  extension mapping; a field named `ByteSize`, `CopyFrom` or `DESCRIPTOR`
  still ends `forensics match` in a traceback on one backend or both. Those
  are scheduled for 0.19.0.

- **`lint` accepts a complete descriptor set in any file order** (audit
  finding R23-C2). The loader added files to the pool in the order the
  inputs listed them. A set that listed a file before one it imports, or
  several sets passed with the importing one first, failed with
  `error[lint-missing-imports]` and exit 2 under upb, even though every file
  was there (0.15.1's pure-Python runtime accepted such a set, and this
  release's stricter loading had carried the failure to it). `diff`, `compat`, `storage` and `forensics` already
  sorted. Files are now added dependencies first. A dependency that no set
  holds is still `error[lint-missing-imports]`, naming the input that needs
  it. An import cycle, which no order can load, is now
  `error[lint-pool-conflict]`. When two inputs hold a file of the same
  name, the first is still the one loaded, and the files lint reports on
  stay in input order. Every input is now read before any file is loaded,
  so when inputs are broken in more than one way, an input that cannot be
  read (`error[lint-bad-input]`) is reported before a missing import in an
  earlier one. Both exit 2.

- **`lint --proto` lints a file it reaches through `..`, and fails on most
  files it cannot match** (audit finding R15-X1). Lint predicted the name the
  compiler would give each file from
  the include paths, and linted only the files whose predicted name came
  back. A path that steps back out of an include through `..`, such as
  `proto/a/../b/bad.proto` with `-I proto`, was predicted as
  `a/../b/bad.proto`, but protoc and protoxy both name it `bad.proto`, so
  lint skipped the file and, with nothing else wrong, exited 0. The
  prediction now passes over such an include the way both compilers do
  (checked against protoc 3.21.12 and protoxy 0.7). A named file that still
  does not come back, such as one protoc renames through a
  `-I VIRTUAL=DIR` mapping, now fails the run: a `not linted:` line names
  each such file, then `error[lint-compile-failed]` and exit 2. That check
  counts names, so it holds only while nothing else in the compile takes the
  name lint predicted: when another input's compile emits a file under it,
  for a path or include written with two leading slashes, or under `protoc`
  for an include mapping, lint lints that file in place of the named one
  and exits by the other files' findings, as 0.15.1 did (Known issues). A
  named file shadowed by a same-named file earlier on the include path is
  still not detected. `compat`, `diff` and `storage` use only the compiled
  schema and are unchanged.

- **A `.proto` file name can no longer print its own `error[lint-…]` line.**
  In `--proto` mode, lint printed each compile diagnostic's message to stderr
  as it came. Some messages quote the input, such as the same-basename
  collision, which names the file, so a file name holding a newline could
  start a line of its own that a CI script grepping `error[lint-` would take
  for lint's. Control characters in those messages now print as spaces, as
  they already did in the compiler-output lines below them. Exit codes are
  unchanged.

- **`storage scan`, `head` and `count` exit 2 when reading the data file
  fails partway** (audit finding R27-C3). An I/O error after the first
  record, from a failing disk or a dropped network mount, escaped as a
  traceback and exit 1, the code `lint` and `diff` use for findings, and
  `count --quiet` read it as "zero matches" even after a record had matched.
  The error now ends the scan as an incomplete one: the records read before
  it still reach stdout, `count` prints its partial count, and the command
  exits 2 with `Error: cannot read <file>: …`, under every `--on-error` mode.
  A closed stdout (`scan … | head -1`) is a write error, not a read error,
  and still exits 1 quietly, as before. `--format parquet` already exited 2.
  `head -n 0` reads no record, so an error closing the file there is not a
  read that failed: it exits 0 with no error on stderr (`--on-error warn`
  prints only its `matched 0 records, 0 faults` summary), where 0.15.1
  printed a traceback and exited 1 (audit finding C16-X1).

- **`compat` now compares declared proto2 extensions and the fields inside
  groups.** The checker compared only a message's declared fields and
  descended only into `TYPE_MESSAGE` fields, so a declared extension that
  changed type, was renumbered, removed or added, and any change inside a
  proto2 group or an editions DELIMITED field, passed at every level, STRICT
  included (audit findings V26, R16-C6, R16-C2, R14-Cnote). An extension is
  paired by its `(pkg.ext)` name and reports what the same change to a
  declared field reports, including `reserved_field_reused` when it takes a
  number the old schema reserved (a reserved field *name* does not apply to
  an extension, whose name is package-scoped). Extensions of
  `google/protobuf/descriptor.proto` options types are custom options and
  are not compared, because which of them a pool holds depends on which files
  were loaded. A group is descended
  only when both sides are groups; a group↔message switch keeps its single
  WIRE finding. `field_type_name_changed` now also fires when a group is
  retargeted to another type. Rule-pack field plugins now also receive each
  declared extension, at its `(pkg.ext)` path, and the fields inside groups.

  *Upgrade impact:* `compat check` can exit 1 where it exited 0.
  `--ignore '(pkg.ext)'` suppresses one extension at any depth, and
  `--ignore 'parent.(pkg.ext)'` suppresses it at one location. A Python
  caller that builds its own pool under the pure-Python runtime must resolve
  each added file (for example with `pool.FindFileByName`) before the checker
  can see an extension declared in another file; protokit's own loaders do.

### Fixed — BREAKING (U7: human and machine output agree on success)

Every report type already recorded when it had come back empty for the wrong
reason — a plugin crashed, `--max-depth` cut the walk short, a lint rule raised.
Some renderers looked and some did not, so one report could print a pass on the
terminal and an error in CI — or, for `lint`, a crashed run could render as a
green JUnit suite. A new internal module, `protokit._trust`, now owns that
question for all five report kinds, and every built-in renderer that states a
success verdict, human or machine, asks it first.

- **`protokit compat` no longer prints a pass over a check that broke** (audit
  finding V23). With zero findings and an error-level diagnostic, `check` / `ci`
  print `INCOMPLETE` instead of `COMPATIBLE`; a `history` entry prints
  `INCOMPLETE` instead of `OK`; `bisect` prints `INCOMPLETE` instead of
  `no break found`. Each lists the reasons. `INCOMPATIBLE` / `BROKEN` / a found
  breaking commit are unchanged — a finding is definitive — but are now
  followed by the reasons too. `history --format junit` gains a trailing
  `…-walk` suite for an error no commit entry carries, which it used to drop.
  Exit codes are unchanged: these runs already exited 2.
- **`protokit compat --format json`: `compatible` is no longer `true` over a
  check that broke.** `check` / `ci` emit `"compatible": false` when there are
  no findings but an error-level diagnostic, and `history` does the same per
  entry (both were `true`). All three compat JSON payloads gain `complete`
  (bool) — `history` per entry as well — so a consumer can tell "nothing
  found" from a check that recorded an error; for `bisect`, whose
  `"breaking_commit": null` *is* the "no break" answer, it is the only way to
  tell. `complete` is `false` for exactly that, an error-level diagnostic, and
  says nothing else about what the check covered.
- **A `--max-depth`-truncated `protokit diff` is no longer reported as equal**
  (audit finding V24). When the cut hides every difference, the human output
  says `INCOMPLETE` and names the subtrees that were not compared, instead of
  a green `Messages are equal.`; `--format junit` reports an error testcase
  instead of a passing suite, and **withholds its `messages-equal` testcase
  entirely** rather than passing it beside the error — that case asserts the
  very equality the run could not establish. The exit code for this case is
  fixed with the rest of the exit-code contract later in this release: it is
  now **2**, not 0.
- **`protokit diff --format json`: `schema_version` is now `"0.2"`.** `equal` is
  `true` only when no difference was found *and* the comparison can be trusted:
  it is `false` for a truncated comparison, and for one carrying an error-level
  diagnostic (previously `true` in both cases). New top-level keys: `complete`
  (bool), false in exactly those two cases — the same meaning it has in the
  compat JSON payloads, and wider than the Python `DiffResult.is_complete`,
  which is about truncation alone — and `truncated_paths` (list of paths),
  naming what a truncation cut. Each difference entry gains `annotations`
  (list of strings, empty when there are none).
- **REPORT-hook annotations are rendered** (audit finding V25). Text attached
  with `ctx.annotate(...)` was dropped by every built-in diff format; it now
  appears as a trailing `[a; b]` in human and JUnit output and as the
  `annotations` list in JSON. In the two text formats a control character in
  an annotation is replaced by a space, so a hook cannot forge a diagnostic
  line or a second verdict; JSON carries the annotation verbatim, since a JSON
  string encodes a newline without forging anything.
- **`protokit lint` no longer renders a crashed run as clean.** When a selected
  rule raised or was never loaded (`rule_exception` / `unloaded_rule`) the run
  produces no findings for that rule, and every format read that as a pass:
  human stdout was empty, `--format junit` emitted a passing `clean` testcase,
  and `--format sarif` emitted `"executionSuccessful": true`. Now human stdout
  ends with an `INCOMPLETE:` block listing each rule, JUnit emits one
  `analysis-incomplete` `<error>` testcase per rule (and no `clean` case), and
  SARIF emits `"executionSuccessful": false`. **A rule is counted once**, not
  once per element it was dispatched over: one rule raising on a nine-field
  message is one line and one testcase naming that rule, not nine. A schema
  that failed to compile counts the same way — it too produced no findings for
  a reason other than cleanliness. The runtime warnings themselves are where
  they were (stderr, `<system-out>`, `runs[].properties.runtime_warnings`), and
  the exit-2 `analysis-incomplete` gate is unchanged; it and every renderer now
  read `protokit._trust`, so the report and the exit code cannot disagree
  about whether the run completed. (A run whose findings are all warnings
  still exits 0, or 1 once they exceed a `--max-warnings` flag or
  `max_warnings` config limit, while its JUnit
  report counts each one as a failure, as in 0.15.1.)
  `--format json` is unchanged: it states no verdict, and carries every runtime
  warning with its category.
- **BREAKING — `protokit lint` wire version `"0.6"` → `"0.7"`** (`lint --format
  json`'s `schema_version`, and `runs[].properties.lint_schema_version` in
  SARIF, which share the constant). `invocations[0].executionSuccessful` was
  false only for a compile error; it is now false whenever `protokit._trust`
  counts the run as incomplete: a compile error, a rule that raised or never
  loaded, or `--exclude` dropping every input. It is not a check that every
  rule ran. A consumer pinned to `"0.6"` sees a run flip from success to failure
  with an unchanged findings list, which is what the field now means. The JSON
  payload's shape is unchanged.
- **A rule pack's finding text can no longer forge a line.** A finding's message,
  its rule id and its path are written by whichever rule pack produced it, and
  every human renderer interpolated them raw: a message containing a newline
  printed an `error[...]:` line at column 0 in `compat`, `history`, `bisect`
  and `lint` output, next to the stable prefixes CI greps for. They are
  flattened now, like the other plugin-authored channels. Machine formats are
  unaffected: XML and JSON encode a newline without forging anything. One
  channel a pack writes is still printed raw, as in 0.15.1: a profile name the
  pack declares, on the stderr `info[lint-pack-profiles]:` line that lint
  prints for an unknown `--profile`, where a newline in it starts a line of
  its own.
- The `protokit diff` human output with differences replaces its separate
  `Errors:` block and truncation footer with one `Not trustworthy` block, and
  an untrusted result with no differences lists its warnings before that block
  rather than after the verdict line. Diagnostic text shown as a reason, or as
  a warning, has control characters replaced by spaces, so a rule pack's
  message cannot forge an `error[…]:` line in the report.

*Upgrade impact:* anything parsing the human output for `COMPATIBLE`, `OK`,
`no break found` or `Messages are equal.` sees those strings only on runs that
recorded no reason they were incomplete. A consumer reading `equal` from
`diff --format json`, or `compatible`
from `compat --format json`, gets `false` where it used to get a misleading
`true`; one that validates a closed key set must accept the new keys
(`complete` everywhere it was added, plus `truncated_paths` and per-entry
`annotations` for diff). A CI dashboard ingesting `lint --format junit` or
`--format sarif` starts showing a crashed-rule run as an error, which is what
its exit code always said. The wording protokit itself adds to human output is
ASCII for `history`, `bisect` and `lint`, and within cp1252 for `compat`, as
those renderers were before; text quoted from a plugin or a compiler is
reproduced as written, minus control characters, so its encoding is the
plugin's to choose.

### Fixed — BREAKING (U8: a run that recorded it did not complete exits 2)

This release's headline outcome. A protokit command that records it could not
finish what it was asked to do now says so and exits 2, where several exited 0.
Every command's exit gate consults `protokit._trust` — the same predicate the
renderers adopted in U7 — so a command's exit code and its own output can no
longer disagree about whether the run finished. Exit 1 keeps its meaning: the
tool ran and found a problem. The predicate reads what a run recorded; an input
skipped without a record still exits 0. Cases known in this release:
`diff` does not compare unknown fields, `lint` does not count the
`extension_unresolved` warnings (see *Still open* under Security above),
`lint --proto` can lint another file in place of one it was given (see Known
issues above), and three `lint` cases scheduled for 0.17.0 (C13-C1, C18-C1,
C18-C2): a descriptor set holding no file lints clean, a misspelled name in
a config `profile` list is dropped without a word, and a configured
`custom_annotation_rules` entry turns off the unknown-profile error.

- **`protokit storage scan` / `head` / `count` exit 2 when records were
  dropped.** `--on-error skip` and `--on-error warn` recover past a corrupt
  record and continue; both then exited 0, so a scan that silently skipped
  records was indistinguishable from one that read the whole file. The good
  records still reach stdout exactly as before, and `skip` still prints no
  line per fault. What changed is whether the process claims the scan
  succeeded: under both modes the run ends with one `Error:` line,
  `at least N record(s) were not read`, naming the first fault. The count is
  a lower bound, because after a damaged frame the scan cannot tell how many
  records the bytes held (audit finding C16-C2). Where a fault has no known
  offset, that line and `warn`'s per-fault `Warning:` line say
  `offset unknown`, where 0.15.1's `Warning:` line said `offset None`
  (C16-C3). `--on-error raise` (the default) is unchanged.
- **`protokit compat history` / `bisect` reject an unresolvable
  `--proto-file`** (audit finding U15-1). A path that does not exist at the
  range's NEW endpoint enumerated zero commits and exited 0 with
  `no commits touch …`, hiding any break in the range. No typo is needed: a
  proto renamed in-repo let a checked-in CI invocation pass forever. Both now
  pre-flight the path and exit 2, as `check --since` already did.
- **A compat rule pack can no longer decide the exit code while it is
  imported, while its `RULES` are read, or while protokit formats its error**
  (audit findings U15-2, C12-C1). A pack whose module body called
  `sys.exit(0)` terminated the run with its own code — exit 0, empty output,
  on a genuinely breaking schema — because `SystemExit` does not derive from
  `Exception`. A pack raising anything other than `AttributeError`/`TypeError`
  while its `RULES` were read escaped as a traceback and exited 1, the code
  reserved for INCOMPATIBLE. And the loader's error line quoted the pack's
  exception, so the pack's own `__str__` ran after the catch: one that called
  `sys.exit(0)` made the run exit 0 with no output, and one that raised made
  it a traceback and exit 1. All of these are exit 2 now, the last with a
  fixed text when the pack's own cannot be had. This covers
  `--compat-rule-pack` only: lint's `--rule-pack` and `--formatter-module`
  each still have a case where a pack decides the exit (Known issues). The
  same class hid two more cases one level further in, also exit 2 now:
  - **A rule *function* calling `sys.exit()` while the check runs.** The loader
    was not the only boundary: the per-rule dispatch inside the checker caught
    `Exception`, so an exiting rule unwound past it and still became the process
    exit code. `protokit compat check`, `ci`, `history` and `bisect` all reached
    it. A rule that exits is now recorded as an error diagnostic naming the rule,
    and the run exits 2 with the schema's real verdict still rendered. The same
    holds for an object the rule returns or raises that exits while the checker
    handles it: a coroutine that calls `sys.exit()` when closed, an awaitable
    whose attribute lookup exits, an exception that exits when formatted into
    the diagnostic, or a rule id (a `str` subclass from the pack's `RULES`)
    that exits when formatted (audit finding R16-X3). An ordinary exception
    there no longer escapes either: a returned awaitable whose `close` or
    `cancel` lookup raises (a `ValueError`, say), or a returned value whose
    type cannot be inspected, becomes the same error diagnostic, where 0.15.1
    let the exception out of `SchemaChecker.check` (`compat check` under upb
    printed it as its `Error:` line and exited 2, as it now does with the
    diagnostic). That diagnostic now reads `plugin returned an awaitable or an
    uninspectable value; async plugins are not supported` for every returned
    awaitable, where 0.15.1's said `plugin returned an awaitable; async
    plugins are not supported`.
  - **A pack raising `KeyboardInterrupt` from its module body.** That reported a
    broken pack to CI as exit 1 — a schema break — where the two sibling pack
    loaders already reported it as a tooling error. The compat loader now matches
    them. An operator's Ctrl-C *during* a check still propagates as it always
    did; only an interrupt raised by the pack's own code at load time is caught.
- **A missing `git` binary is a tooling error, not a schema break** (audit
  finding U15-4). `check --since`, `ci --base` and `bisect` exited 1 on a
  machine without git; only `history` reported it correctly. All four exit 2.
- **A ref that starts with a dash is refused before git can read it as an
  option** (audit finding C12-L1). `check --since` and `--against-base`,
  `ci --base`, both endpoints of `history --range` and `bisect --old` /
  `--new` handed their value to git, which reads a dash-leading argument as
  an option wherever it stands. `history --range --output=X..HEAD` exited 0
  with `no commits touch …`, and an upstream branch named `--fork-point`,
  picked up by `check --against-base` or `ci` with no base given, made
  `git merge-base` answer HEAD, so a breaking change compared COMPATIBLE and
  exited 0. Each such value now exits 2 with `<flag> '<value>': a ref cannot
  start with '-', which git would read as an option`, and never reaches git.
  The other forms already exited 2 once git had run, with `unknown git ref`,
  `bad revision` or, for a `--range` that starts with a dash, git's own
  error; only the message changes. A branch whose name
  starts with a dash is still reachable as `heads/-name`. The guard is narrow:
  `protokit.schema.git` called from Python still hands git what it is given,
  and a ref that names no commit is not refused here (scheduled for 0.18.0).
- **A rule pack's `print()` no longer corrupts machine output or defeats
  `--quiet`** (audit finding U15-3). Rule functions run in-process while the
  report is built and nothing separated their stdout from the CLI's, so one
  `print()` prefixed the `--format json` document — `json.loads` failed on
  protokit's own output — and reached stdout under `--quiet`, whose contract is
  "exit code only". Pack output is captured and re-emitted on stderr, prefixed
  and flattened; it is not discarded, including when the check it was captured
  around goes on to fail.
- **A `--max-depth`-truncated `protokit diff` always exits 2** (audit finding
  U15-7), whether or not the truncation hid a difference. When the cut hid every
  difference the comparison reported no changes and exited 0 on genuinely
  differing messages — U7 fixed the output; the exit code, which is what CI
  reads, did not follow. When the cut left some differences visible it used to
  exit 1, same as any diff with changes; that case is also 2 now, since the
  differences reported are a lower bound and the run did not finish either way.
  The seam draws no distinction between the two — 2 either way — and applies
  under `--quiet` too.
- **`protokit lint` exits 2 when `--exclude` dropped every input file.** The
  CLI short-circuits the engine when a pattern excludes all the files the user
  named, so the run linted nothing — and rendered nothing, and exited **0**. A
  lint gate that silently stops gating is the same shape as the empty
  `--ignore` selector closed in 0.15.1, and `--exclude '*'` in a CI config made
  it permanent. The `all_files_excluded` runtime-warning category now counts as
  an incomplete analysis, so the run exits 2 and says why. **An `--exclude`
  that leaves at least one file standing is unaffected** — it lints that file
  and exits as before; the warning does not fire at all in that case. Two
  sibling categories that also mean a rule did not run
  (`extension_unresolved`, `custom_annotation_extension_unresolved`) stay
  ungated: the first fires on nearly every run whose inputs lack
  `google/api/field_behavior.proto`, and the fix there is to make that rule
  warn only when the schema actually uses the extension — a rule redesign,
  which is 0.17.0's.
- **`protokit forensics match` / `drift` exit 2 on an incomplete run.** Both
  fell off the end of their callback at 0 for every run that did not hard-error.
  A ranking holding a candidate that could not be measured at all — a proto2
  `required` field absent, so its modeled-byte fraction is uncomputable — read
  exactly like a clean sweep: the winner had won a smaller contest and nothing
  said so. The ranking still renders in full. **A candidate the message merely
  does not decode under is not that case** and still exits 0: it was measured
  and ranked last, which is what ranking one message against several schema
  versions is for. A message that parses under *no* candidate remains exit 2, as
  before. `drift` still exits 0 on divergences — they are what it was asked to
  find.
- **`protokit compat history --format sarif` no longer drops a diagnostic.** An
  aggregate diagnostic sharing a per-entry one's commit and message but
  carrying a *different* path was treated as a restatement of it and skipped,
  so the seam reported two reasons and `--format junit` emitted two `<error>`
  elements while SARIF emitted one notification. It keys on the same
  `(commit, path, message)` triple the seam does now.
  `executionSuccessful` was already `false`, so no document ever claimed
  success — the count was short, not the verdict.

*Upgrade impact:* every change above moves a path from exit 0 (or, for the
rule-pack, missing-git, and truncated-diff-with-differences cases, exit 1) to
exit 2. A pipeline that treats any non-zero exit as failure sees runs start
failing that used to pass; each one is a run where protokit did not analyse what
it was asked to, and the exit code was the last surface still saying otherwise.
**There is no opt-out flag.** A switch restoring a silent fail-open would be a
supported way to keep shipping breaks, and it would outlive the release that
introduced it. The four most likely to fire in an existing pipeline are
`storage` under a non-default `--on-error`, `compat history`/`bisect` over a
`--proto-file` that has been renamed, `diff --max-depth` in CI over messages
that already differ — that one used to exit 1 like any other diff with changes
and now exits 2 — and `lint` under an `--exclude` pattern that happens to match
every input. All four are worth checking before upgrading. `protokit lint`'s
`analysis-incomplete` gate itself shipped in 0.15.1; what changed here is its
reach, which now includes an all-excluded run.

### Fixed — BREAKING (U5: custom options on descriptor-set schemas)

`protokit.options.get_option_value` could not read a custom option from a schema
loaded out of a descriptor set or compiled into its own pool — which is every
schema protokit builds itself. `desc.GetOptions()` returns protobuf's built-in
options class, and that class refuses an extension declared in any pool but the
default one. The helper caught the refusal and returned `None`: the same answer
as an option that is not there. A new internal module, `protokit._extensions`,
now re-reads the options through the pool that declares the extension, and the
helper shares it with the option-aware lint rules, which had been doing the
re-read by hand.

- **`get_option_value` returns custom options on isolated pools** (audit finding
  V9). Scalar, string, repeated and message-typed extensions, and dotted
  sub-field paths into them, now resolve on a pool built from a
  `FileDescriptorSet` — including `FieldHookContext.left_pool` / `right_pool`
  when the differ compares descriptor-set-loaded messages — instead of reading
  as `None`. Presence is unchanged: a registered but unset extension still reads
  as `None`, and so does an extension of another options type (a method option
  asked of a field), now decided by an explicit check instead of a caught
  `KeyError`.
- **`get_option_value` accepts service, method and oneof descriptors on both
  protobuf backends.** Under upb a `MethodDescriptor` and a `OneofDescriptor`
  expose no `file`, so the helper raised `AttributeError` for them there and
  worked under pure-Python; they now reach their pool through their service and
  message. `ServiceDescriptor` already worked and is now documented.
- **Under upb, what the process has registered in protobuf's default pool no
  longer changes what a custom option reads as.** upb builds `GetOptions()` by
  decoding an element's options a second time, through the default pool's
  extension registry, and keeps what it had when that decode fails. Once the
  process had registered an extension of the same options message there
  (importing a generated `_pb2` module does), a schema already loaded into its
  own pool could read wrong. With the schema's own extensions registered and
  one option's bytes malformed, the options after it read as absent and the
  malformed one came back as a partly-filled message instead of raising. With
  an unrelated extension that uses the same number for another type, every
  byte well formed, a string option `'hello world'` read as `'he'` and the
  options after it as absent, or an `int32` option `7` read as `1` under a
  `bool`. An unrelated extension of `FeatureSet` did the same to every custom
  option on an editions field that declares `features`. `get_option_value`,
  `custom/<suffix>` rules, `options/field-behavior-consistent` and `compat`'s
  `options_changed` now read the option's bytes from the file the descriptor
  was built from; `options_changed` compared the `7` above with an `8`, both
  read as `1`, and reported nothing. Pure-Python read all of these correctly.
  (`options_changed` leaves a field's `features` out of the bytes it
  compares, so a change to `features` alone is still reported by no rule;
  see Known issues.) One thing nearby is unchanged, on both backends, and
  `tests/core/test_audit_default_pool_reparse_pins.py` pins it: protokit
  itself still parses a schema's files through that registry. A descriptor
  set loaded *after* an unrelated extension took one of its numbers is
  refused as unparseable where the option's bytes do not decode as the other
  type, and loaded with the value rewritten where they do (the `7` above is
  stored, and read, as `1`). And where they do not decode,
  `check_compatibility` raises `DecodeError` on a schema loaded *before*
  that, as it did in 0.15.1 under upb.

- **Under upb, options that leave a required field unset can be read and
  compared.** upb builds a pool from a file whose field options hold an
  `uninterpreted_option` with `name_part` and `is_extension` unset. protoc
  never writes one, pure-Python refuses the file, and protokit's own loaders
  refuse it on both backends, so this reaches only a caller who builds the
  pool with `AddSerializedFile` and hands it to the Python API. There,
  `check_compatibility` raised `EncodeError` for the message that field is
  in, as it did in 0.15.1, and `get_option_value` raised it for every option
  on that field: both serialized the options with protobuf's required-field
  check. They now serialize the bytes as they are.

- **A value `get_option_value` returns is the caller's to change.** In
  0.15.1, on both backends, a repeated or message-typed option read from a
  descriptor in the default pool (generated code, or a file added there) was
  the container the descriptor itself holds, so changing it
  (`value.append(2)`, setting a field of the message, also one reached by a
  sub-field path) changed what every later read of that option returned;
  each read now returns its own copy, with two exceptions that return the
  container the descriptor holds. Under pure-Python, a read of one of two
  messages, or two enums, that a file declares under one name, or of
  anything declared inside such a message or enum (upb refuses that file).
  On either backend, a read made with too little stack left to parse the
  descriptor's file.

- **A custom-option read answers for the option its path names** (audit
  findings C02-C2, C01-C2). Under pure-Python, a sub-field path such as
  `pkg.rules.max` was answered from a sibling extension with the same last
  name, `(pkg.max)`, and so was a path whose middle segment named an enum, an
  enum value, a service or the extension itself; it now reads the sub-field,
  or `None`. Under upb, a closed-enum option holding a number its enum does
  not declare read as `0`, where pure-Python read it as absent; it now reads
  as absent on both backends, through `get_option_value` and the custom
  annotation rules. For a schema loaded from a descriptor set that is
  0.15.1's answer; for descriptors from generated code, and for `lint`, it is
  a change under upb, and the upgrade table has both rows. Under upb, a path
  holding a NUL character was read up to the NUL; it now reads `None`, as
  under pure-Python. Not changed: lint's custom annotation rules still
  resolve a sub-field path to the sibling extension under pure-Python
  (scheduled for 0.17.0), and a path with a leading dot still reads
  differently on the two backends.

- **A repeated option typed as a map entry is refused by name.** protobuf
  has no map extensions, but a hand-written descriptor set can declare a
  repeated extension of an options message whose type is a map entry. Under
  upb, reading such an option ended the interpreter, in `get_option_value`
  and in `protokit lint` with a custom rule naming it, where 0.15.1 returned
  `None` and exited 2. The read now raises `DecodeError` naming the option,
  on both backends, also for such an extension inside the option's own
  message; an element that does not carry the option still reads `None`.
  protokit's loaders now refuse such a set outright (next entry), so this is
  what a pool you build yourself gets. A singular extension typed as a map
  entry is not refused by the read (Known issues): under upb an element
  carrying it returns the entry message, and under pure-Python protobuf
  raises its own `ValueError` on every element, where 0.15.1 returned
  `None`.

- **Every loader refuses an extension typed as a map entry.** A hand-written
  descriptor set can declare one, and so can a `.proto` that sets
  `option map_entry = true` by hand, which `protoc` 3.21 and protoxy compile
  (`protoc` 36 refuses it). Under upb, a payload setting such an extension
  ended the interpreter in `diff`, `storage` and `forensics match`, in the
  string check this release added, where 0.15.1 exited 0 for `diff`,
  `storage count` and `forensics match`. Every command that loads a
  descriptor set or compiles a `.proto` now refuses the schema with exit 2 on
  both backends, naming the extension and its map entry type (`lint`:
  `error[lint-bad-input]` for a descriptor set). A pool you build yourself
  and pass to the Python API is not checked (Known issues).

*Upgrade impact:* of the first four entries, in a process whose default pool
declares no extension that overlaps the schema's, one built-in verdict
changes, for one input: a `custom/<suffix>` rule configured for an element
kind its option cannot annotate, where the option extends an ordinary message
and the descriptor set does not include `google/protobuf/descriptor.proto`,
now reports a
`rule_exception` warning and exits 2, where 0.15.1 reported nothing and exited
0 (a row in the upgrade table). With `descriptor.proto` in the set, such a rule
already reported the warning, and only its text changes: it is now the same on
both protobuf backends instead of each backend's own wording. No other built-in
command's verdict or findings change, apart from one hand-written schema with its
own upgrade row (a `google.api.field_behavior` declared on a message other than
`FieldOptions`): no built-in check calls the helper, and the lint rules already
re-read options through the schema's pool. Where the
default pool does overlap, under upb, a `custom/<suffix>` or
`options/field-behavior-consistent` rule now reports on options it read as
absent in 0.15.1, and `compat` reports `options_changed` for an option change
it compared as equal. A differ hook
or a checker plugin that gates on `get_option_value(...) is not None` over such a
schema starts firing on annotations it silently skipped until now. Those
annotations were always there; the helper could not see them. An option whose
stored bytes do not parse as its declared type — a corrupt descriptor set — now
raises `DecodeError` instead of reading as `None`. The fifth entry changes
no built-in command's answer: it reaches only code that changes a value the
helper returned and then reads the option again. The last three entries
change what `get_option_value`, `lint` and every loader answer for the inputs
they name, under upb or on both backends; each change has a row in the
upgrade table.

### Fixed — BREAKING (U6: frozen result types stay frozen)

protokit's result types are frozen dataclasses annotated `tuple[...]`, but
`frozen=True` only stops attribute rebinding: a record handed a list stored the
caller's list. Of the 25 public records with a collection field, nine converted
some of theirs, each its own way, and sixteen converted none. A new internal
module, `protokit._records`, now does the conversion for all of them, and a
reflection test builds every public frozen record from lists, sets and dicts to
keep it that way.

- **A result built from a list no longer changes when the list does** (audit
  findings V6, V11). `DiffResult(differences=items)` followed by
  `items.append(d)` used to flip `bool(result)`, and a `CompatibilityReport`
  built from a list flipped `is_compatible` the same way; `hash()` of either
  raised `TypeError`. Every collection field of a public frozen record is now
  stored as a tuple (a frozenset for `LintProfile.rule_ids`, a read-only
  mapping for the `Mapping` fields, the record's own copy for the `dict`
  fields), whatever the caller passed. Where the elements are pairs or paths —
  `MatchPolicy.approx_overlays`, `CompatibilityPolicy.custom_rules` and
  `message_rules`, `CompiledSelection.paths` — each element is owned as a tuple
  too, so a caller's inner list is not shared either. The records covered are
  `DiffResult`, `Difference`, `FieldPath`, `MatchPolicy`,
  `CompatibilityReport`, `HistoryReport`, `BisectReport`,
  `CompatibilityPolicy`, `CompileResult`, `LintCompileDiagnostic`,
  `LintFinding`, `LintReport`, `LintProfile`, `LintRuleSpec`, `CycleEdge`, the
  lint contexts, `DriftReport`, `MatchReport`, `FidelityReport` and
  `CompiledSelection`. `MatchReport` and `DriftReport` also gain a
  `diagnostics` field, a tuple that defaults to `()`: a positional
  construction is unaffected, and `dataclasses.asdict()` of either record
  now carries a `diagnostics` key.
- **A string where a collection belongs is refused, not split** (V11).
  `HistoryReport(entries="abc")` was accepted as three one-character entries
  and crashed later, in `history_report_to_dict`; `MatchPolicy`'s
  `approx_overlays` did the same to a string. A `str`, `bytes`, `bytearray` or
  mapping (which iterates as its keys alone) in a collection field now raises
  `TypeError` naming the field. Every other iterable — a generator, a set, a
  `range` — is still accepted. `MatchPolicy`'s `ignore` and `as_set` still take
  a single selector string, as before. A mapping field (`Mapping` or `dict`)
  refuses anything that is not a mapping: `LintFinding(params=["ab"])` used to
  store `{"a": "b"}`.
- **`Diagnostic.level` must be `"info"`, `"warning"` or `"error"`** (V7).
  `Diagnostic(level="fatal")` was accepted and then counted in neither
  `DiffResult.warnings` nor `DiffResult.errors`, so a report carrying it read
  as clean. It now raises `ValueError`, and so do `CommitDiagnostic.level` and
  `LintCompileDiagnostic.level`, whose readers test for `"error"` the same way.
  No built-in emitter passes a computed level, so this hardens the public
  constructors; it fixes no built-in output.
- **`BisectReport` takes `breaking_commit` and `breaking_findings` together**
  (V11). A report naming no breaking commit while carrying breaking findings
  read as "no break" to a consumer keying on `breaking_commit`. Setting one
  without the other now raises `ValueError`. `protokit compat bisect` always
  sets both.

*Upgrade impact:* no built-in command's output changes. Code that constructs
these records itself can now see errors it did not see before: a string, bytes
or a mapping in a collection field raises `TypeError`, an unknown `level`
raises `ValueError`, and so does a half-set `BisectReport`. A field that used
to hand back the caller's own list now returns a tuple, so code that appended
to `report.findings` after construction gets an `AttributeError` instead of a
silently changed report. `LintFinding.params` and
`LintProfile.rule_severity_overrides` no longer accept a list of key/value
pairs, and neither does the multi-kind form of `LintRuleSpec.severity` /
`message_template` (a list there was stored as-is); pass a dict. A rule pack declaring `@lint_rule(profiles="name")`
with a single string now fails at import; pass `profiles=("name",)`. The
string used to be kept as it was and matched profile names as a substring.
A `Mapping` field keeps a `MappingProxyType` it is given without copying it,
so a caller who wraps their own dict in one still shares that dict; any other
mapping is copied.

### Fixed — `protokit diff` exit codes

- **A malformed selector now exits 2, not 1** (audit finding U15-6). `--ignore`,
  `--treat-as-map` and `--filter` values the path grammar rejects — a dotted or
  parenthesised value it cannot parse, or a registration conflict — raised a
  `ValueError` that escaped as a traceback with exit code 1, the code documented
  for "messages differ", which a CI gate would read as a genuine difference.
  They are usage errors and exit 2 with an `Error:` line like every other bad
  flag. A bare name is not validated and matches nothing, as before.

### Fixed — pure-Python protobuf runtime

The three defects an earlier version of this Unreleased entry listed as known
issues (V34, V10 and V1) are closed; the *Known issues* section above is a new
list. Each was the same shape: protokit inferred a fact about the runtime
from an exception only the upb backend raises, so under
`PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION=python` it silently took the wrong
branch. All three now assert the fact explicitly, which also makes them
backend-neutral rather than merely fixed (KTD6).

- **`protokit compat`, `protokit forensics match` / `drift`, and the schema
  pytest helpers no longer crash on pool-built schemas** with
  `descriptor.Error: Descriptor does not contain serialization`. Reserved
  ranges, reserved names and proto3-`optional` flags are read from the owning
  file's serialized `FileDescriptorProto`, which both runtimes retain, instead
  of from `Descriptor.CopyToProto`, which only upb implements for pool-built
  descriptors (V34). Under upb, the per-check cache of those `optional`
  flags was keyed by the `id()` of a descriptor object that upb creates on
  demand and frees, so on a large schema a later message could be answered
  with an earlier one's flags: `compat` reported `oneof_membership_changed`
  for fields whose oneof had not changed and missed some whose oneof had.
  Each entry now holds its descriptor and answers only for it (the upgrade
  table has the row).
- **`protokit lint` no longer exits 0 over a descriptor set with missing
  imports.** The pure-Python pool resolves lazily, so a missing import that
  upb rejects at `pool.Add` was never observed; resolution is now forced with
  an explicit `FindFileByName` probe at every descriptor-pool population site,
  and a missing import routes to `error[lint-missing-imports]` with exit 2 on
  both runtimes (V10).
- **The storage fidelity probe reports "cannot measure" (`None`), not a byte
  delta, for a proto2 message missing a required field.** Under pure-Python
  it returned `0` when the message held no unknown fields and their size
  otherwise. It no longer depends on the `EncodeError` only upb raises (V1).
- **A descriptor set the pure-Python runtime rejects now fails cleanly.** A set
  that parses but that the runtime refuses to build (an unreadable field
  default, an out-of-range `public_dependency`, a `oneof_index` past the last
  oneof) raised a raw
  `ValueError`, `IndexError` or `AttributeError` under the pure-Python runtime,
  where upb raises a typed error. So did a set the runtime cannot parse at all:
  a string that is not UTF-8 raised `UnicodeDecodeError`, and very deep nesting
  raised `RecursionError`. `protokit lint` crashed with a traceback and exit 1
  instead of an `error[lint-...]` code and exit 2, and `protokit forensics` and
  `protokit storage --desc` crashed the same way. Both descriptor-pool
  population sites and every descriptor-set parse site now convert these
  failures, so each command exits 2 with an error message on both runtimes. The
  pure-Python runtime still accepts some sets that upb rejects, such as
  duplicate field numbers; protokit does not add its own validation for those.
  A negative `oneof_index` still ends the process under upb, as in 0.15.1,
  because upb's own `pool.Add` cannot survive it; pure-Python loads it when,
  counted from the end, it names a declared oneof, and otherwise now refuses
  it the same way, where 0.15.1 raised `IndexError` (Known issues). A set
  the pure-Python runtime loads and then fails on at first use is not
  covered either (Known issues).
- **A descriptor set with a file name that is not UTF-8 no longer crashes
  `protokit lint` under upb.** upb parses such a string and returns it as
  bytes, so the file loaded and a lint rule later failed reading its name,
  taking the engine's error handler down with it (traceback, exit 1). protokit
  now rejects any non-UTF-8 string in a descriptor set when it loads it, which
  is where the pure-Python runtime already rejected it; lint reports
  `error[lint-bad-input]` and exits 2.
- **A message the pure-Python runtime cannot parse is a decode failure, not a
  crash.** A proto3 string that is not UTF-8 raises `UnicodeDecodeError` there,
  and very deep nesting raises `RecursionError`, where upb raises
  `DecodeError` for both. `protokit diff` crashed on the deep nesting (a
  non-UTF-8 string already reached its parse error and exited 2),
  `protokit forensics match` crashed instead of ranking the candidate as
  `decode_error`, and `protokit storage` let the exception escape past
  `--on-error`. All three now treat it exactly as a `DecodeError`. That
  includes the fidelity measurement `forensics match` takes of a candidate
  the message parses under: a message nested a few hundred levels deep
  through a `repeated` field can parse and then exhaust the stack while it is
  measured, which ended the ranking in a traceback and exit 1 in 0.15.1, and
  now ranks the candidate `decode_error` (audit finding C17-C4). A message
  that parses but is nested too deep to print still ends `storage scan` with
  `failed to render record` and exit 2, as in 0.15.1.

- **A repeated message-typed extension no longer crashes the pure-Python
  runtime.** That runtime builds a message class only when asked, and nothing
  asks for the element type of a *repeated* message-typed extension, so
  parsing one raised `AttributeError: 'Descriptor' object has no attribute
  '_concrete_class'`. Singular message extensions, scalar ones and repeated
  scalar ones were unaffected, and so was upb. Two things changed:
  - **Payloads.** `protokit diff`, `storage scan`, `storage count` and
    `forensics match` crashed with that traceback and exit 1 on a payload
    holding such an extension, at the top of the message or anywhere inside
    it, even when comparing a payload with itself, unless a field the message
    declares has the extension's element type, which built the class first. The class protokit
    resolves for a message type now comes with the class of every
    message-typed extension the message can reach. That also lets a
    message-set item parse: its decoder raised `NameError` on an item whose
    class nothing had built.
  - **Custom options.** `get_option_value` raised the same error for a
    repeated message-typed option (the shape of
    `(google.api.resource_definition)`), and for every other option on an
    element that carried one, and the option-aware lint rules read options
    through the same code. The read now builds the class the error names
    and parses again. An option whose value is a message-set failed the
    same way with a different error, `NameError: name 'message_factory' is
    not defined`, from protobuf's own message-set decoder; the read finds
    the missing class there too. 0.15.1's `get_option_value` returned `None`
    for all of these (see U5), so it never raised either error. 0.15.1's lint
    rules read options by hand and did, under pure-Python: a custom
    annotation rule or `options/field-behavior-consistent` on an element
    carrying a repeated message-typed option failed with `rule_exception` and
    exit 2, and `options/field-behavior-consistent` on an element carrying a
    message-set valued option ended in the `NameError` traceback and exit 1.
    Both now run, and the upgrade table has the row.

`tests/pure_python_expected_failures.txt` is now empty: the full suite passes
under the pure-Python runtime with no known-failure list, and the
`test-pure-python` CI cell is a required check (see Internal).

### Changed — BREAKING (protobuf 4.25 or later)

- **protokit requires `protobuf>=4.25.0`; 0.15.1 accepted `4.21.0`.** The
  declared floor sat four minor lines below anything CI ran: the one job on
  an old protobuf installs `4.25.*`. Under pure-Python on protobuf 4.21 to
  4.23, `get_option_value` reads every custom option on a schema in its own
  pool as absent (measured on 4.21.0, 4.21.12, 4.22.5 and 4.23.4; 4.24.0 and
  later read them, and upb reads them on every line), so the U5 fix above
  did not hold there. The floor is now the line CI installs, and a test
  holds the two together. The `< 6` ceiling is unchanged.
- **An editions schema needs protobuf 5.26 or later; on 4.25 protokit now
  refuses it.** protobuf 4.25 loads an `edition = "2023"` file without
  complaint and reads every feature in it as unset: a `DELIMITED` field is an
  ordinary length-prefixed message, a `LEGACY_REQUIRED` field is not
  required, and a scalar field with explicit presence has none. Every answer
  protokit gave about such a schema there was computed from a different
  schema. On 0.15.1 with protobuf 4.25.9, `protokit diff` over two payloads
  that differ inside a `DELIMITED` field printed `Messages are equal.` and
  exited 0; on 5.27.5 the same command reported the difference. Every loader
  now refuses an editions file on a runtime that does not apply its
  features, with a message naming the file and the installed protobuf:
  `diff`, `compat`, `storage` and `forensics` exit 2, and `lint` exits 2
  with `error[lint-bad-input]` for a descriptor set and
  `error[lint-compile-failed]` for `--proto` (after a `diagnostic[unexpected]`
  line naming the refusal; `protoc` 3.21 rejects `edition` itself before
  protokit's check is reached). The check asks the runtime, not its version
  number. Measured: 4.25.9 ignores features; 5.26.1, 5.27.0, 5.27.5 and
  5.29.5 apply them. A pool you build yourself and hand to the Python API
  is not checked.
- **CI now runs the whole suite on the floor, on both backends.** The floor
  job ran the storage tests alone, so the defect above failed 50 to 66 tests
  on protobuf 4.25 with nothing running them. A test fails if the job
  narrows again.

*Upgrade impact:* an environment that pins `protobuf` below 4.25 cannot
install 0.16.0 without moving that pin; `pip` reports the conflict instead of
installing. An environment on 4.25 that feeds protokit an editions schema
gets exit 2 where it got an answer, and has to move to protobuf 5.26 or
later. Nothing else changes for an environment already on 4.25 or later.

### Fixed — installation

- **Every command runs on Python 3.10 with only the runtime dependencies**
  (audit finding R22-C1). On 3.10, `protokit` imports `assert_never` from
  `typing_extensions`, which it did not declare, and the CLI loads that
  import on every run. So since 0.7.0, every command crashed with
  `ModuleNotFoundError: No module named 'typing_extensions'`, `--help`
  included, unless something else had installed the package. protokit now
  declares `typing_extensions>=4.1` for Python older than 3.11. Python 3.11
  and later install nothing new. A new CI job installs the package with no
  extras on Python 3.10 and runs every command's `--help`; before, every CI
  job that installed protokit installed the dev extras, which pull in
  `typing_extensions` through mypy.
- **The `dev` extra now requires `packaging>=23`.** A maintenance script
  that compares version numbers imports it directly, so it is declared
  rather than assumed. An environment that installs `protokit[dev]` with
  `packaging` pinned below 23 has to move that pin; `pip install protokit`
  without the extra is unaffected.

### Fixed — documentation

- **`protokit lint --help` no longer promises exit 0 for a run that did not
  complete.** The EXIT CODES block described `0` as any run without findings,
  which stopped being true when U8 gated the analysis-incomplete categories:
  `lint <schema> --exclude '**/*'` produces no findings and exits 2. `0` now
  reads "clean run that completed", and `2` names the incomplete analysis
  alongside the lint-internal and usage errors it already listed. Help text
  only; no behaviour change.
- **README's Requirements section lists every runtime dependency.** It named
  `protobuf >= 4.21.0` and `click` and nothing else, so the `< 6` ceiling on
  `protobuf` was missing, and so were `pathspec` and the two Python 3.10
  backports (`tomli`, `typing_extensions`). The section now matches what
  `pip install protokit` resolves, and a test compares it with
  `pyproject.toml`. Documentation only; no dependency changed.

### Internal

- Field enumeration has a single owner, `protokit._fieldview.FieldView`,
  replacing `_descriptors.get_field_map()`. It indexes by name *and* number
  and can reach a message's declared extensions, which the previous helper
  could not — its `is_extension` filter was vestigial, because
  `Descriptor.fields` never contains extensions in the first place. Both are
  private APIs; no supported surface changes.
- Custom-option reads have a single owner, `protokit._extensions` (layer 0). It
  re-reads a descriptor's options through the class of the options message an
  extension extends, and `protokit.options.get_option_value`, the synthetic
  `custom/<suffix>` lint rules and `options/field-behavior-consistent` all go
  through it. The lint package's two hand-written copies of that re-read are
  gone, and so is `protokit.schema.lint._extension_access.get_pool_bound_options_class`,
  the class builder they used; the builder is now private to the seam. Both
  modules are private APIs; no supported surface changes. `protokit/options.py`
  and the new module join the ruff and `mypy --strict` ratchets.
- Collection fields on frozen records have a single owner, `protokit._records`
  (layer 0). `tests/meta/test_frozen_records.py` discovers every public frozen
  dataclass (exported in an `__all__`, or with no underscore in its class or
  module name) and checks each collection field by building the record from a
  list, a set and a dict it then mutates. A new public record that the test
  cannot build fails by name. `message/model.py`, `schema/model.py`,
  `schema/profiles.py` and the new module join the ruff and `mypy --strict`
  ratchets.
- The `test-pure-python` CI cell is a required check on `main` (U23, the
  tighten step the cell was landed with in U2). Its job-level
  `continue-on-error` and advisory banner are gone, the presence ratchet
  (`tests/meta/test_pure_python_cell_presence_ratchet.py`) now fails if
  either returns at job or step level, and branch protection lists
  `test-pure-python` while no longer listing `parity`, which ci.yml has
  always said must not be required. A pure-Python-only failure now blocks a
  merge the same way a upb failure does.
- The installed-version lookup has a single owner,
  `protokit._cli_utils._get_protokit_version` (audit finding V3). The two
  byte-identical `_protokit_version` wrappers in the lint and compat
  formatters are gone, and the history and bisect SARIF renderers no longer
  import the compat one, so the built-in formatters are no longer coupled to
  each other for a version string. `tests/meta/test_version_lookup_single_owner.py`
  fails if a module other than the owner reads `importlib.metadata`, imports
  the lookup from anywhere else, or wraps it again.
- The comment in `protokit/formatters/__init__.py` now gives the real reason
  its eager-load order is safe (audit finding V4). Each
  `from protokit.formatters import <helper>` loads that submodule fresh, and
  no submodule imports the package back. The old comment credited the
  `sys.modules` cache. The import-layer test that pinned this shape checked
  only the `_builtin_*` modules; it now covers every submodule, including the
  shared `_junit_xml`, `_sarif_json` and `_registry` helpers.
- Four comments and docstrings that stated something false now state what
  the code does (audit finding D6), and `tests/meta/test_doc_claims.py`
  checks each one against the running library:
  - The map-key docstring in the compat checker said a map's key "is always
    a scalar and not user-visible". The user declares the key type, and the
    checker never compares it. The docstring now says so, and names the gap
    that follows from it: changing a map's key type passes at every level
    (audit finding V20, fixed in a later release).
  - `protokit.schema.lint.model` credited its `TYPE_CHECKING` import with
    making `typing.get_type_hints(LintReport)` work. It does not: the call
    raises `NameError` unless `LintCompileDiagnostic` is passed in `localns`.
    The comment now says that, and the limitation is kept on purpose so the
    cold-import contract holds.
  - `load_pool_from_path` and the CLI loader built on it promised a protobuf
    parse exception for a malformed file. A file that does not parse or build
    raises `DescriptorPoolError`, as `load_pool_from_bytes` does, and an
    unreadable path raises `OSError` (on the pure-Python runtime this needed
    the fix under "Fixed — pure-Python protobuf runtime").
  - The lint package's `_cli_utils` module said it was loaded only with the
    CLI. The lint engine, the config and custom-rule loaders, and some
    built-in rules import it at module load. `import protokit.schema` and
    `import protokit.schema.lint` still do not.

  All four modules are private; no behaviour changes.
- The ruff and `mypy --strict` ratchets now cover every module this release
  touched: `_descriptors.py`, `_pools.py`, `schema/checker.py`,
  `schema/rules.py`, `schema/cli.py`, and the whole `formatters/` and
  `message/` packages, including `message/differ.py`. The two packages
  replace their per-file entries. The cleanup changes no behaviour. The one
  change a user could see, rewrapping `protokit diff`'s option declarations,
  leaves `--help` byte-identical.

## 0.15.1 — 2026-08-30

### Security
- **Two CI gates reported success on runs where the analysis never
  completed.** *Found by an internal whole-codebase audit (V31, V33), not a
  user report. No exploitation is known. Recorded under `Security` rather than
  `Fixed` because a gate that silently stops gating is a security-shaped
  failure for a tool whose only job is gating, and because the project's
  pin-to-minor guidance means the most exposed users are the least likely to
  read a routine entry. Disproportionate for a published advisory: protokit is
  pre-1.0 with no known production deployment. Present in all released
  versions through 0.15.0.*

  - **`protokit compat … --ignore=` (empty value) suppressed every finding and
    still printed `COMPATIBLE` with exit 0.** `--ignore` parses its value as a
    dotted `FieldPath` and filters by segment prefix; an empty string parses to
    the root path `()`, which prefix-matches every finding in the report. A
    pipeline whose `--ignore` argument came from an unset shell variable
    therefore ran a compatibility check that could not fail.

    `SchemaChecker.ignore("")` now raises `ValueError`. The rejection lives at
    that single owner rather than at the CLI flag, because every entry path
    reaches it: `--ignore=` on `check` / `ci` / `history` / `bisect` (now a
    usage error, **exit 2**), `CompatibilityPolicy(ignore_paths=("",))`, and
    direct API callers. An earlier revision of this fix guarded only the CLI
    and left both Python paths silently suppressing every finding.

  - **`protokit lint` exited 0 when a rule crashed, including under
    `--max-warnings 0`.** The engine correctly catches a raising rule and
    records a `rule_exception` runtime warning rather than aborting the run —
    but the CLI computed its exit code purely from `report.findings`, and a
    rule pack that crashes on every element produces *zero* findings. A CI job
    gating on `protokit lint` saw a clean, empty report and passed. The same
    held for `unloaded_rule`: a rule the resolved profile names but the engine
    never loaded. (`unloaded_rule` has no known reproduction through the
    ordinary CLI — profile composition only registers rule ids it just loaded —
    so it is gated for correctness rather than because a user pipeline is
    currently reaching it. It is deliberately absent from the upgrade table
    below for that reason.) Both now exit **2** with a new
    `error[lint-analysis-incomplete]:` stderr code, **after** the report is
    rendered, so the findings that were produced remain visible.

  - **`protokit compat` stderr could be forged through `--ignore` and
    `--compat-rule-pack`.** `FieldPath.parse` embeds the offending path
    *unquoted* in its `ValueError` text, and the compat CLI interpolated that
    exception raw, so a newline in a flag value rendered as a second stderr
    line — one that could begin with the `error[lint-…]:` prefix CI scripts
    grep on, forging a gate result. The same class was already fixed on the
    `lint` side; the compat side now uses the same `_safe_for_stderr` sanitizer
    at its rule-pack, `--ignore`, and diagnostic emission sites. Carriage
    returns, NUL bytes, and ANSI escapes are collapsed too.

### Note for contributors

- Five existing tests asserted `exit_code == 0` for a lint run whose analysis
  did not complete — four crashed-rule cases and one `unloaded_rule` case. They
  codified the fail-open rather than catching it. Their assertions change to
  `== 2` in this release. If you maintain a fork or a
  local test suite that pins the old exit code, that is the change to make.
  A classification meta-test now forces every `LintRuntimeWarning` category
  into exactly one of gated / deferred / advisory, so a future category meaning
  "a rule did not run" cannot silently land outside the gate.

### Known residual

- **`protokit lint --exclude` matching every file still exits 0.** When
  exclusion filters drop every file, the engine is short-circuited and an empty
  report renders as a clean pass — structurally the same shape as the
  `--ignore=` fail-open fixed above. It is deliberately *not* gated here:
  excluding everything is an explicit user instruction, and a per-directory CI
  matrix where some directories legitimately match nothing would start failing.
  The `all_files_excluded` runtime warning is still emitted, and a test pins
  the carve-out so changing it is a visible decision. Two further categories
  (`extension_unresolved`, `custom_annotation_extension_unresolved`) likewise
  mean a rule did not run and are not gated; `extension_unresolved` fires on
  nearly every run whose inputs lack `google/api/field_behavior.proto`, so
  gating it requires first making that rule fire only when the schema actually
  *uses* the extension. All three are tracked for the release that introduces a
  single run-trustworthiness predicate.

### Changed — BREAKING
- `protokit lint` gained the `analysis-incomplete` error code, extending the
  documented `_LINT_ERROR_CODES` set from 15 to 16. The lint exit-code contract
  in `README.md` now records that exit 2 also covers an incomplete analysis.
- Runs that previously exited **0** (or **1**) with a `rule_exception` or
  `unloaded_rule` runtime warning now exit **2**. This is the intended
  break: those runs were reporting on an analysis that did not finish. There is
  no opt-out flag. A switch that restored the silent fail-open would be a
  supported way to keep shipping breaking changes, and it would outlive the
  release that introduced it. To go green, fix or remove the failing rule
  pack, or drop the unloaded rule id from the profile.
- Runs that previously exited **0** with an empty `--ignore` value now exit
  **2**. To restore the previous *intent*, omit the flag; to keep suppressing a
  specific subtree, pass its dotted path.
- *(API)* `SchemaChecker.ignore("")` now raises `ValueError` instead of silently
  suppressing the entire report. `CompatibilityPolicy(ignore_paths=("",))` still
  *constructs* successfully and raises on its first `.check()` call, since it
  routes through `SchemaChecker.ignore` at check time; moving that check to
  construction is deferred with the rest of the frozen-record normalization
  work.

  | Change | What starts happening |
  |---|---|
  | `compat check\|ci --ignore=` | exits 2 (usage error) instead of 0 with `COMPATIBLE` on a schema with breaking changes |
  | `compat history\|bisect --ignore=` | exits 2 instead of 0. These commands never printed `COMPATIBLE`: they printed `OK`/`BROKEN` per commit, or `no commits touch <file>` on an empty walk |
  | `compat history\|bisect` with **any** malformed `--ignore` value, on a walk that finds **no commits** | exits 2 instead of 0. Previously the checker was built inside the per-commit loop, so an empty walk never validated the flag at all — every malformed value was accepted silently, not only the empty one |
  | `SchemaChecker.ignore("")` *(API)* | raises `ValueError` instead of suppressing every finding and reporting no breaks |
  | `CompatibilityPolicy(ignore_paths=("",)).check(...)` *(API)* | raises `ValueError` on first use; construction still succeeds |
  | `lint` with a rule pack whose rule raises | exits 2 (`error[lint-analysis-incomplete]:`) instead of 0, at every `--max-warnings` setting including `0` |
  | `lint` with **both** a crashed rule and findings that would otherwise have produced exit 1 | exits 2 instead of 1 — exit 1 asserts the tool ran and found a problem, which is unavailable when part of the analysis did not run. Findings that would have exited 0 (INFO, or WARNING under an unexceeded `--max-warnings`) move 0 → 2 by the row above |

## 0.15.0 — 2026-08-30

> **Upgrade note.** This release is dominated by an internal code audit that
> found and fixed defects in every module — the `Security`, `Fixed — BREAKING`
> and `Fixed` sections below enumerate them. **Twenty** can turn a passing
> pipeline red on upgrade **without any schema or code change on your side** —
> in every case because protokit previously returned a wrong answer quietly.
>
> The table is scoped to that one question. A fix whose previous behaviour was
> already a crash, a hang, or a non-zero exit is **not** listed, however
> user-visible: there was no passing pipeline to break. Rows marked *(API)* are
> unreachable from the CLI today and affect only direct Python callers.
>
> | Change | What starts happening |
> |---|---|
> | `enum_value_number_changed` (new rule) | `compat` now fails on an enum renumbered under an unchanged name — previously reported COMPATIBLE at every profile |
> | Columnar fidelity oracle | extensions on *nested* types are now reported; `--fidelity error` may raise at bind where 0.14.0 wrote the file |
> | Cycle-truncated cache | recursive schemas surface breaks that were silently dropped, so `compat` may report more findings |
> | `get_option_value` | returns `None` for an unset extension instead of its type default |
> | `storage --where ''` | exits 2 (`empty expression`) instead of silently scanning every record |
> | `storage -I` with `--desc` | exits 2 instead of accepting an import path it could never apply |
> | `proto_matcher(expected, partial=…)` | raises `MatcherError` instead of returning a default-policy matcher |
> | `diff --max-depth -1` | exits 2 instead of accepting a negative depth and comparing anyway |
> | `diff --proto-path` outside `--proto` | exits 2 instead of accepting an import path it could never apply |
> | `to_parquet(fidelity=…)` with an unknown value | raises `ValueError` instead of silently behaving like `warn` and writing the file |
> | `treat_as_map` re-registered with a different key | raises the documented `ValueError` instead of silently keying on one key while checking the other |
> | a formatter or rule pack calling `sys.exit(0)` | the CLI exits 2 with a pack/formatter error instead of exiting 0 with no output |
> | `storage --where` on a `float` field | the literal is now narrowed to float32, so a predicate that matched every record can match none — `--where 'score != 0.1'` went from matching all to matching nothing (`count --quiet` 0 → 1) |
> | `storage --where` with `nan` or an out-of-float32-range literal | exits 2 (`WhereError`); 0.14.0 accepted the predicate and scanned normally |
> | `treat_as_map` on a one-sided subtree | `DuplicateKeyError` / `MissingKeyError` now fire where an added/removed subtree previously produced diffs, so `compare()` raises where it used to return |
> | `lint` `[severities]` on a multi-kind `custom/…` rule | the override now reaches every kind-mangled sibling, so a *promotion* surfaces findings that were filtered out before and `lint` exits 1 |
> | `strict_schema=True` | emits type-name diagnostics for two previously-clean cases: a differing root message type, and a value-type change inside an **empty** map |
> | a source whose `read()` returns `None` *(API)* | `length_delimited` raises `FrameError`; 0.14.0 treated it as clean EOF and silently dropped the remaining frames |
> | rendering a `DiffResult` that carries an error diagnostic *(API)* | JUnit output sets `errors="1"` and adds an `<error>` testcase, and the human renderer stops saying "Messages are equal." The matching CLI exit-2 wiring is prospective — `protokit diff` registers no hooks, so it cannot populate `result.errors` today |
> | a map whose key or value type changed | records a `TYPE_CHANGED` difference, so `diff` exits 1 where an *empty* such map previously compared equal and exited 0 (a populated one crashed) |
>
> Field hooks also now fire for one-sided subtrees, which means opt-in callers
> see diagnostics or hook invocations they did not before. None of these are
> new restrictions; each is a true positive that was always missing.

### Added
- **`protokit forensics match` — schema-less single-message schema identification
  (Phase 2, increment 1).** A new read-only `forensics` command namespace. Given
  one serialized proto message that carries no co-located schema and a set of
  candidate `.proto` (or `FileDescriptorSet`) versions, it ranks which version
  most plausibly produced the message and reports an honest verdict —
  `clean_winner`, `multiple_clean_matches`, or `no_clean_match` — never asserting
  that a candidate *is* the schema. Fit combines parse outcome, the modeled-byte
  fraction (`1 − unmodeled / total`), and declared-field coverage, so an exact
  producer outranks a superset that also models every byte. Each candidate
  resolves to its own isolated descriptor pool. `--format human | json` (the JSON
  carries a `schema_version`); `--max-message-bytes` caps the input before it is
  read; `--max-residual-bytes` and `--tie-margin` tune the verdict. New public
  API `protokit.forensics.match` with `Candidate` / `CandidateFit` /
  `MatchReport`, and a `ForensicsError` / `MessageTooLargeError` family.
- **`protokit forensics drift` + a schema-less wire-format field walker (Phase 2,
  increment 2).** A net-new walker decodes the top-level `(field_number,
  wire_type)` observations from raw, untrusted message bytes with no descriptor —
  rejecting an over-long varint or a length prefix past the buffer, flagging
  groups without recursing, and capping work to the top level. `forensics drift`
  reconciles those observations against one chosen candidate schema and reports
  per-field divergences: an undeclared tag, a wire-type mismatch on a declared
  field, a reserved tag in use, or a proto2 declared `required` field absent.
  Wire-type fit is judged over *every* occurrence of a tag, so a correct
  occurrence cannot mask a wrong one on a repeated or repeated-on-the-wire
  field; a packable repeated scalar still accepts both packed and unpacked. A populated declared
  proto2 extension counts as declared. The same reconciliation powers a `match`
  tie-break that re-orders a near-tied top group by per-field wire compatibility.
  New public API `protokit.forensics.drift` with `DriftReport` / `FieldDivergence`.
- **New built-in compat rule `enum_value_number_changed` (WIRE / BOTH),
  bringing the built-in set to 18.** An enum value that keeps its name but is
  assigned a new number fell through every existing enum rule — the two
  name-matched rules see the name on both sides, and `enum_number_reused` is
  number-keyed so it needs the number present on both sides. `E {A = 1}` →
  `E {A = 2}` was therefore reported fully compatible while being a
  bidirectional wire break: old bytes carrying `1` name nothing under the new
  schema, and new producers emit `2` the old schema cannot name. The rule
  compares each surviving name against its set of numbers, so `allow_alias`
  enums only fire when a name's own number genuinely moved.

### Changed — BREAKING
- **Enum renumbers now fail `protokit compat` at every profile.** Schema pairs
  that renumber an enum value under an unchanged name previously reported
  `COMPATIBLE` with zero findings; they now emit an `enum_value_number_changed`
  WIRE / BOTH finding, so `compat` exits non-zero even under the narrowest
  `WIRE` profile. This is a true-positive that was always missing — but CI
  pipelines pinned to the old behaviour will start failing. Suppress per path
  with `SchemaChecker.ignore(...)` if a renumber is deliberate.
- **`protokit.options.get_option_value` now honors extension presence.** An
  extension that is *registered* in the pool but never *set* on the descriptor
  used to come back as its type default — `0`, `""`, `b""`, an empty
  sub-message, or a proto2 `default_value` — so the documented usage
  `if get_option_value(fd, "pkg.limit") is not None:` fired on every
  unannotated field in a schema. Tier 1 now gates on `HasExtension` (on
  emptiness for repeated extensions, where `HasExtension` is unsupported) and
  returns `None` for an absent option, as the docstring's strict-presence
  promise always claimed. **Breaking for the previously documented proto3
  carve-out:** the docstring said proto3 scalar extensions return the type
  default because proto3 doesn't track unset-vs-default. That carve-out was
  wrong — extension fields carry explicit presence whatever the syntax of the
  file declaring them — and proto3 extensions now read as `None` when unset
  like every other kind. Callers that relied on the default-return must read
  `descriptor.GetOptions().Extensions[ext]` directly.


### Security
- **Path traversal in the git-ref `.proto` extractor (`protokit compat`).**
  *Found by an internal code audit, not a user report. No exploitation is known
  and no affected user has been identified — protokit is pre-1.0 with no known
  production deployment of the `compat ci` flow. Documented here rather than as
  a published advisory for that reason. The flaw was present in all released
  versions through 0.14.0 that expose
  `protokit compat check | ci | history | bisect`.*

  When protokit extracted a `.proto` import tree from a git ref, it composed the
  on-disk write path as `dest / import_path` without validating `import_path`.
  Because `pathlib` **discards** the left operand when the right is absolute
  (`Path("/tmp/x") / "/etc/passwd"` is `Path("/etc/passwd")`), a `.proto`
  containing `import weak "/abs/path";` — or a `..` traversal — escaped the
  temporary extraction directory and **overwrote an arbitrary file the invoking
  user could write**, with either a fixed synthetic stub or content taken from
  the ref. Only the package identifier written *into* the stub was sanitised;
  the write *location* was not.

  *Impact:* file destruction/overwrite within the invoking user's own
  permissions, not code execution or privilege escalation — the compiler is
  never pointed at the escaped path, and the written content is either a fixed
  stub or the ref's own bytes. *Reachable via:* the documented
  `protokit compat ci` fork-PR flow, where the compared ref is untrusted by
  design; a purely local `compat check` against your own refs was never at
  risk. *Fixed by:* a single containment helper
  (`protokit.schema.git._safe_dest_path`) that both write sites must go through;
  it rejects absolute paths, `..` segments, and anything resolving outside the
  extraction directory. A repo-tracked proto import can never legitimately be
  any of those, so no valid schema is rejected.

### Fixed — BREAKING
- **The `proto_matcher` fixture's fluent form now rejects single-call policy
  keywords instead of dropping them.** `proto_matcher(expected, partial=True)`
  reads as configuring the matcher, but the policy keywords are single-call-only:
  the fluent branch returned a **default-policy** matcher and discarded them. A
  test written that way silently asserted something stricter than its author
  intended, and passed only while the messages happened to be fully equal.
  Passing any of `partial` / `as_set` / `ignore` / `presence` / `approx` /
  `margin` / `fraction` to the one-message form now raises `MatcherError`
  naming each offender and its fluent equivalent (`.partially()`,
  `.ignoring(...)`, …). Passing a keyword at its default value is still a no-op.
  **This can turn a passing test into an error** — that test was not applying
  the policy it named.

- **`protokit storage` now rejects two flag forms it used to accept and ignore.**
  Both silently discarded what the user asked for:
  - An **empty `--where ''`** was truthiness-tested, so it read as "no filter"
    and every record was returned. It now reaches the expression compiler like
    any other value and fails with `empty expression` (exit 2) — the contract
    `--fields ''` already had.
  - **`-I` / `--proto-path` alongside `--desc`** was parsed and dropped, because
    a descriptor set carries its imports already resolved and nothing on that
    branch reads an import path. It is now a usage error (exit 2) naming the
    `--proto` branch it belongs to, like the other flag-group violations.

  **Both change an exit code**: a script passing either form previously exited 0
  and now exits 2. Neither could ever have done what it looked like it did.

- **`protokit lint --profile basic` now resolves the buf-compatibility alias
  instead of exiting 2.** The `basic` → `recommended` and `minimal` →
  `essentials` aliases were applied only to `[tool.protokit.lint] profile`; the
  `--profile` flag bypassed the coercion boundary, so the same name that linted
  fine from `pyproject.toml` failed on the command line with
  `error[lint-unknown-profile]`. Both tiers now normalize (strip + lowercase)
  and resolve aliases in one place. **This changes an exit code**: a script that
  passes `--profile basic` previously always exited 2 and now lints for real
  (exit 0 or 1, per findings). `--profile minimal` still fails, unchanged and on
  both tiers: no built-in pack declares the `essentials` profile it aliases to.

### Fixed
- **`protokit diff` exits 2 when the comparison itself is untrustworthy.**
  `Diagnostic`'s contract is that an `error` means the tool broke and "CI
  callers should treat any `error` as a fail-closed condition **even if** the
  filtered findings list is empty". Only the JUnit formatter honoured it, via
  its `errors=` attribute; the process still exited `1 if has_changes() else 0`,
  so an equal-but-broken comparison exited **0** under every format — including
  the JUnit one whose own report said `errors="1"` — and `--format human`
  printed "Messages are equal." on top.

  An error now yields exit 2 regardless of format and regardless of how the
  differences came out, matching the documented `0 = equal, 1 = different,
  2 = error` ladder and `compat`, which already exits 2 on diagnostics before
  reporting a verdict. Error outranks "different": 2 is the error rung, not a
  louder 1. **Warnings are unchanged** — diff's warning channel is routine (a
  skipped map comparison emits one), unlike compat's. The human formatter no
  longer claims equality it cannot vouch for, reporting "No differences found,
  but the comparison is not trustworthy:" above the error instead.

  Reachability, stated plainly: the diff CLI registers no hooks, so
  `result.errors` is only populated through the Python API today. This closes
  the contract for those callers and wires the CLI correctly ahead of a hook
  surface; it is not currently reachable by a `protokit diff` invocation.

- **`protokit diff --format junit` now surfaces error-level diagnostics, on
  their own testcase.** `diff_junit` hard-coded `errors=0` and piped only
  `result.warnings` into `<system-out>`, so `result.errors` reached no part of
  the output: a plugin crash or hook exception during a comparison that found no
  differences rendered as `tests=1 failures=0 errors=0` and a passing
  testcase — a green CI job on a comparison the engine itself calls
  untrustworthy, which is exactly what `Diagnostic`'s contract says must fail
  closed.

  The diagnostic is reported as an `<error>` on a **separate** `diagnostic`
  testcase, not alongside the `<failure>` on the verdict testcase. The JUnit
  schema models `<testcase>`'s content as a choice of *at most one* of
  `skipped | error | failure`, so emitting both children produced a document
  strict consumers reject — and several CI systems report an unparseable report
  as "no test results found", reintroducing the same blank-green outcome through
  another door. Separate testcases also keep `tests` counting cases, so
  `tests - failures - errors` never goes negative for aggregators that derive a
  pass count that way. This matches `compat`, `bisect`, and `lint`, which
  already give each error diagnostic its own testcase.

- **`equals_proto` now fails the assertion when the value under test is not a
  protobuf message, instead of raising `AttributeError`.** The matcher handed
  the value straight to the differ, which reached for `item.DESCRIPTOR`, so
  `assert_that("nope", equals_proto(msg))` surfaced a stack trace rather than
  the mismatch the assertion was written to report. A hamcrest matcher is
  handed whatever the caller passed and owes a verdict on it: a non-message
  cannot match a message, so it is now a plain mismatch whose description reads
  `was not a protobuf message: <'nope'>`. A message of a *different* type was
  never affected — the differ already reported that as an ordinary mismatch.

- **`lint`'s R6 deprecated-replacement rules no longer scale quadratically with
  file size.** Each of the five rules resolved its element's leading comment by
  walking the file's *entire* `SourceCodeInfo` for one matching `Location`, and a
  rule fires once per element — so the cost of linting one file grew with the
  square of its size. A message with 100 / 200 / 400 / 800 deprecated fields cost
  **11 / 42 / 168 / 677 ms**, the exact 4x-per-doubling signature. The
  `{path: leading comment}` map is now built in a single pass and cached per file
  for the duration of an `engine.run()`, which is all the rules ever needed:
  the same walk now costs **1.0 / 1.7 / 3.2 / 6.4 ms** — linear, and 106x faster
  at 800 fields. Findings are unchanged; the index preserves the old scan's
  first-`Location`-wins tie-break. This was the second measured quadratic found
  by the audit (the JUnit one is also fixed in this release).

  The cache is keyed per engine and reset on each `engine.run()`, so a long-lived
  runtime that recycles an engine across sessions re-indexes rather than serving
  a stale map. That per-engine/per-run mechanism now lives in one shared helper
  (`protokit.schema.lint._engine_run_state`) rather than being open-coded a third
  time; the two existing dedup call sites were migrated onto it.

- **`reserved N to max;` no longer OOM-kills every `compat` subcommand.**
  The `reserved_field_reused` rule expanded each reserved range into a `set` of
  integers. The standard proto idiom `reserved 1000 to max;` round-trips as
  `end = 536_870_912`, so a single such declaration allocated ~536.8M ints —
  **~32 GB measured by extrapolation (588 MB at 10M), ~107 s** — and the rule is
  a default that runs on every visited message pair, so any schema using that
  idiom killed the process instead of returning a report. Reserved ranges are
  now normalized once per message pair — sorted, merged, vacuous ranges dropped
  — and membership is a binary search, which is all the rule ever needed:
  `to max` now completes in **1.9 KB and 0.018 ms**. The sibling walker in
  `protokit.forensics._drift` already used the pair shape; the fix brings
  `protokit.schema.rules` in line with it.

  Normalizing rather than scanning also avoids trading the memory exhaustion
  for a CPU one: a linear `any(start <= n < end ...)` membership test is
  O(fields x ranges), measured at **2.4 s** for a schema declaring 10,000 small
  reserved ranges against 10,000 fields — ~800x slower than the set form it
  replaced. Binary search over merged ranges returns that to **0.008 s**.
  Verified behavior-preserving against the original implementation by
  differential test: 311 range configurations x 72 probes, zero divergence.

- **The columnar structural fidelity oracle now inspects the whole reachable
  message graph, not just the bound root type.** 0.14.0 enumerated declared
  proto2 extensions on the bound descriptor only, so an extension declared on a
  reachable *nested* type — the common real shape, where GTFS-RT / NYCT extend
  the nested `TripDescriptor` rather than the `FeedMessage` root — was reported
  clean even though `ptars` dropped it from the Parquet. A conversion that
  previously returned `dropped_extensions=()` may now report those extensions,
  and under `--fidelity error` may raise `FidelityError` at bind where 0.14.0
  wrote the file. The Arrow-side match stays deliberately non-recursive (the
  produced-column check applies to root extensions only), extensions on types
  the root cannot reach are still not reported, and the precedence ladder
  (recursion → structural → decode fault → per-record) is unchanged.
- **A cycle-truncated subtree is no longer cached and replayed elsewhere
  (`compat` on recursive schemas).** The per-type-pair cache stored
  `findings[start_idx:]` unconditionally, including for a pair whose subtree the
  in-progress cycle guard had cut short. Given `Root{m:M, n:N}`, `N{m:M, tag}`,
  `M{n:N, leaf}` with `N.tag` changing `string`→`bytes`, the walk enters `N`
  first, cuts the cycle at `M.n`, caches `M`'s amputated result, and replays it
  at `Root.m` — so only `n.tag` was reported and `m.n.tag` vanished. Anyone
  running `--ignore n` saw a clean schema while a wire break survived. Truncated
  pairs are no longer cached; untruncated pairs still are, so acyclic schemas
  pay nothing.
- **An unclassified `git show` failure now exits 2, not 1.** `compat`'s
  documented contract is `0`=compatible / `1`=incompatible / `2`=error, but an
  unclassified git failure escaped as a traceback and Click exited 1 — so a
  pipeline gating on exit codes recorded a compatibility **break that never
  happened**. Reproducer: `compat ci --base <ref> --proto-file ../outside.proto`,
  where git reports "is outside repository", matching none of the classifier
  substrings. Corrupt object DBs, an unreadable `.git`, and gitlinks landed the
  same way. `_git_show`'s deliberate bare `raise` is preserved — the failure is
  now caught and routed at the CLI boundary, so an unknown git error stays
  loudly unknown rather than being mistaken for a missing import.
- **`MessageDifferencer.compare()` no longer crashes on a map whose key or
  value type changed across pools, and no longer reports such a map as equal.** The outer `_types_compatible` gate only
  inspects the map field itself, which is `TYPE_MESSAGE` (the synthetic
  MapEntry) on both sides regardless of the entry's value type, so the change
  slipped through and a raw `str` was pushed onto the message work stack,
  raising `AttributeError: 'str' object has no attribute 'DESCRIPTOR'`. The
  resolved value descriptors are now gated too: the comparison records a
  `TYPE_CHANGED` difference for the map's value type and skips comparing the
  values.

  The map's **key** type is gated the same way and for the same reasons. A
  `map<string, V>` -> `map<int32, V>` change crashed with
  `TypeError: bad argument type` on the `key not in left_map` membership test
  when either map was populated, and compared **equal** when both were empty.

  Recording a difference is what makes this mirror the map↔repeated
  precedent rather than only appearing to. That sibling gets its difference
  from `_check_schema_evolution`, which runs *before* the skip; only the value
  comparison is skipped. `_check_schema_evolution` is as blind to a map's key
  and value types as the outer gate is — both sides are the same synthetic
  MapEntry message — so this branch has to record them itself. Diagnosing alone would have been worse than the
  crash it replaced: `has_changes()` ignores diagnostics, so two maps holding
  entirely different data compared **equal** — `proto_match` passed,
  `diff --quiet` exited 0, and the human CLI printed "Messages are equal."
  while suppressing the warning.
- **`strict_schema=True` no longer misses declared type drift inside an empty
  map.** The declared-type check reads the field's `message_type.full_name`,
  which for a map field is the *synthetic MapEntry* — identical on both sides
  whatever the entry declares — so the check was a no-op for maps and
  `map<string, OldValue>` vs `map<string, NewValue>` was reported only by the
  per-entry check, i.e. only once a key was populated. That made schema
  validation depend on runtime data, which is precisely what the declared check
  exists to avoid ("drift is still caught when the sub-message is unset"). Map
  fields now compare the entry's declared *value* message types. The existing
  dedupe keeps a populated map reporting once, not twice.

- **`strict_schema=True` now validates the ROOT message type.** The check lived
  inside `_check_schema_evolution`, only reached from the per-field loop with a
  left/right field-descriptor pair; the root work item carries no field
  descriptor, so the root pair was never validated. `diff_messages(Left(x=1),
  Right(x=1), strict_schema=True)` on two identically shaped types in isolated
  pools returned zero differences **and** zero diagnostics — exactly the case
  the option exists to catch. Nested drift still warns exactly once at the same
  path as before; `strict_schema` defaults to `False`, so only opt-in callers
  are affected.
- **Field hooks now fire for leaves emitted from a one-sided subtree.** Six
  `_make_leaf_diff` call sites appended their `Difference` straight to the
  accumulator, bypassing hook dispatch, so a VALIDATE or REPORT hook silently
  did not run for an added or removed subtree — while the identical leaf added
  under an already-present parent got both. Hook coverage depended on whether
  the parent happened to exist on the other side. A hook that raises is turned
  into a Diagnostic on these paths exactly as it already was elsewhere.
- **JUnit output no longer emits XML-invalid code points.** `xml_safe_text`
  stripped only the ASCII controls, but XML 1.0's `Char` production also
  excludes lone surrogates (U+D800–U+DFFF) and the noncharacters U+FFFE /
  U+FFFF. ElementTree serializes all of them happily, so protokit wrote a JUnit
  file every XML consumer rejects while still exiting 0/1 as if the run were
  fine — the CI job reports a parse error instead of the result. The reachable
  vector is the rendered `FieldPath` (a `map<string,X>` key lands in the
  `<failure>` body raw), not field values, which `repr()` already escapes.
- **A formatter or rule pack can no longer flip a red CI gate green.**
  `load_formatter_packs` wrapped only `importlib.import_module` in its
  SystemExit / KeyboardInterrupt / Exception chain, but `load_formatter_pack`
  iterates `module.FORMATTERS` *after* import returns — so a pack could defer
  its payload into `__iter__` and reach a guard catching only `FormatterError`
  and `(AttributeError, TypeError)`. A `sys.exit(0)` there terminated the CLI
  with **exit 0 and no output**. Both blocks now share the same three-arm chain.
- **A plugin exception can no longer forge a protokit verdict line on stderr.**
  Exception messages were interpolated raw into single-line output, so a
  formatter raising `ValueError("boom\nError: schema is compatible")` emitted
  two physical lines, the second carrying the stable `Error:` prefix CI scripts
  grep for. Same forge existed against the `error[lint-CODE]:` family via a rule
  pack whose module body raises. Control characters are now neutralized at the
  interpolation site; `_scrub_exc_message`'s separate OSError filename redaction
  is unchanged (the two-layer composition is deliberate).
- **`protokit diff` routes unreadable inputs to exit 2 instead of "different".**
  A directory argument passed Click's `exists=True` check (`dir_okay` defaults
  True) and the resulting `IsADirectoryError` escaped as a traceback with exit
  1 — the code reserved for "messages differ". Both halves of the guard are
  needed: `dir_okay=False` for the common case, and an `OSError` catch for the
  delete/chmod race Click cannot see.
- **`protokit diff --max-depth -1` no longer reports differing messages as
  equal.** `--max-depth` was the lone numeric CLI option typed as a bare `int`.
  A negative value truncates the root work item (depth 0), so every difference
  disappeared and two genuinely different messages printed "Messages are equal."
  and exited 0. Now an `IntRange(min=0)` usage error, matching storage,
  forensics, and lint.
- **`length_delimited` rejects a non-blocking stream instead of truncating it
  silently.** A `RawIOBase.read()` that returns `None` means "no data ready",
  not "end of stream", but the frame reader tested it with `if not chunk:` —
  and `None` is falsy — so a non-blocking source was read as a clean EOF. At a
  frame boundary the iterator simply *ended*: the scan reported success and
  every remaining frame was dropped, with no error and no short-read signal.
  A `None` mid-scan now raises `FrameError`. **This turns a silently-wrong
  success into a loud failure**, so a Python caller that consumed the shortened
  iterator without noticing now sees an exception.

- **`storage scan --where` rejects `nan` and out-of-range `float` literals.**
  The literal was coerced with a bare `float()`, so `--where 'score == nan'`
  compiled and matched nothing (nan never compares equal), and a literal past
  the float32 range compiled against a `float` field it could never equal.
  Both were indistinguishable from a correct empty result. They are now
  `WhereError` (exit 2) naming the reason.

- **`storage scan --where` compares a literal against a 32-bit `float` field in
  float32.** The literal was coerced to a double for both `float` and `double`
  fields; a `float` field stores `0.1` as `0.10000000149011612`, so
  `--where 'score == 0.1'` matched **zero records on a file where every record
  matched** (and `count --quiet` exited 1, indistinguishable from a correct
  empty result). The literal is now narrowed through `struct` exactly as an
  assignment to the field would be; the double branch keeps full precision.
- **`forensics match` keeps the modeled fraction in the tie-break key.** The
  near-tied top group was sorted by `(-compat, -coverage, index)`, discarding
  the modeled-byte fraction — so two candidates leaving *different* residuals
  were treated as tied and the input index decided, letting a candidate leaving
  3 unmodeled bytes outrank one leaving 2. That produced a table whose rank-1
  row is the worse fit, a "clean match" verdict on it, and **an answer that
  flipped when the `--schema` flags were reordered**, contradicting the module's
  own determinism contract.
- **`forensics drift` bounds group nesting depth in the wire walker.** The group
  stack grew without limit, and the `_MAX_OBSERVATIONS` amplification guard sits
  inside `if not group_stack:` so it provably could not fire once a group was
  open. 64 MiB of repeated start-group tags — the *default* `--max-message-bytes`,
  no flag needed — drove ~1456 MB RSS and ~8.8 s before the typed error; raising
  the cap scaled without bound (512 MiB → ~11 GB), which in a constrained
  container is an OOM kill rather than a clean exit 2. Depth is now capped at
  100, protobuf's own recursion limit, so no legitimate message is rejected.
- **`--proto` compile failures now show the compiler's own error text.** The
  `error[lint-compile-failed]:` path promised "see stderr for details" while
  emitting only protokit's own summary line ("protoc compilation failed"); the
  `file:line:col: ...` text the compiler actually produced, plus the failing
  command and its exit code, were carried on the diagnostic and never rendered
  by any code path — not even under `--format=json`, which exits before
  formatter dispatch. They are now echoed as indented continuation lines,
  sanitized through the shared stderr helper so compiler output cannot forge a
  stable `error[lint-...]:` prefix line.
- **`treat_as_map` now raises on a conflicting re-registration, as documented.**
  Configuring the same selector twice with different keys silently overwrote the
  dict store while the parallel path list appended — and lookup reads the path
  list first, so the engine kept keying on the *first* key while every conflict
  check (including `ignore_fields`' key-field guard) read the *second*. Ignoring
  the key field actually in use was therefore accepted. The documented
  `ValueError` for "the same field is already configured with a different key"
  now fires; an identical repeat stays a no-op.
- **Partial matching no longer leaks a vacuous ADDED for an empty `treat_as_map`
  element.** Under `set_partial()`, an actual-only keyed element was suppressed
  when populated (its one-sided subtree hits the partial gate) but reported as
  ADDED when it had no populated fields — so an extra *empty* element failed the
  match while an extra *real* one passed. The actual-only branch now suppresses
  under partial like `map<k,v>` and index-paired repeated fields already do;
  `treat_as_set`'s strict KTD-8 carve-out is unaffected.
- **`treat_as_map` key validation now also fires inside a one-sided subtree.**
  When a whole sub-message was added or removed, the leaf emitter derived key
  brackets itself instead of going through the shared extractor: duplicate keys
  silently collapsed two elements onto one identical path, and an element
  missing its key was demoted to an index bracket. `compare()` documents
  `DuplicateKeyError` / `MissingKeyError` unconditionally, so a **schema+data
  pair that previously produced diffs may now raise** — but only where the same
  data raises already when the other side happens to carry the subtree.
- **`--formatter-module` no longer mislabels duplicate formatter names as
  built-in shadowing, and repeating the same pack is a no-op.** A pack whose
  formatter name collides with one another pack already registered reported
  `formatter pack 'X' conflicts with a reserved built-in name: ... already
  registered`; it now reports `failed to load formatter pack 'X': ...`, leaving
  the reserved-name prefix to genuine built-in collisions. Repeated
  `--formatter-module P --formatter-module P` (the flag is repeatable) used to
  hard-fail with exit 2 on the pack's own second registration and now dedupes,
  matching `lint --rule-pack`. New public
  `protokit.formatters.ReservedFormatterNameError` (a `FormatterError`
  subclass) makes the two cases type-distinguishable; `except FormatterError`
  still catches both.
- **`PROTOKIT_PROTOC_TIMEOUT` can no longer disable the protoc timeout
  ceiling.** Only a finite, positive value is honoured; `0`, a negative
  number, `nan` and `inf` now fall back to the 60s default instead of killing
  every compile instantly (`<= 0`) or restoring the indefinite hang the
  ceiling exists to prevent (`nan`/`inf`).
- **`treat_as_map` re-registration with a different key now raises.** The
  selector was stored twice — a dict (last-wins) and an append-only path list
  (first-wins at lookup) — so re-registering desynced them: the engine keyed on
  the *old* key while every conflict check read the *new* one, which let
  `ignore_fields` ignore the key field actually in use. The documented
  `ValueError` now fires; an identical repeat stays a silent no-op.
- **Partial mode no longer leaks an ADDED for an actual-only `treat_as_map` key
  whose element is empty.** A *populated* extra element was suppressed (its
  one-sided work item hit the partial gate) while an *empty* one emitted a
  vacuous `ADDED` — so an extra empty element failed the match and an extra real
  one passed. Now consistent with `_compare_map` / `_compare_repeated`;
  `treat_as_set`'s force-emit carve-out is untouched.
- **One-sided `treat_as_map` subtrees now validate keys.** An ADDED/REMOVED
  subtree derived its brackets inline instead of through the shared validator,
  so duplicate keys silently collapsed two elements onto one identical path and
  an element with an unset proto2 key was demoted to an index bracket.
  `DuplicateKeyError` / `MissingKeyError` now fire as they do on the two-sided
  path; valid data produces byte-identical paths.
- **`protokit lint` `[severities]` overrides reach every kind-mangled custom
  rule.** A key naming a bare `custom/<suffix>` whose spec declares multiple
  `element_kinds` applied to only the *first* one, so a severity override
  silently governed part of the rule family — while the `"off"` sentinel already
  applied to all of them.
- **An invalid `min_severity` now names the out-of-set value** instead of
  reporting the Python type (`got 'str'`), which the `isinstance` guard directly
  above already proved. Matches the two sibling severity coercers.
- **`forensics` rejects field numbers past protobuf's legal maximum.** The wire
  walker emitted any tag as an observation, so `536_870_912` and `2**35` walked
  clean and an impossible field number could reach a `drift` or `match` verdict —
  input protobuf's own parser rejects outright.
- **An unrecognised `fidelity=` value is now an error, not a silent `warn`.**
  `to_parquet(..., fidelity="strict")` behaved like `warn` — writing the file
  when the caller plainly meant `error`. It now raises `ValueError` naming the
  valid set.
- **A deep `.proto` import chain no longer exhausts the stack.**
  `_transitive_file_descriptors` recursed per file, so a 1200-deep valid chain
  raised `RecursionError` instead of converting. Now an iterative post-order DFS;
  emitted order is unchanged.
- **JUnit assembly is no longer quadratic.** `add_testcase` scanned children
  *forward* for the seeded `<system-out>` on every insert, rescanning every prior
  testcase: 20,000 findings took **4.49 s**. The scan now runs backwards (the
  element is always second-to-last), making each insert O(1). Output is
  byte-identical.
- **History SARIF no longer notifies each CLI diagnostic twice.** The per-entry
  and aggregate passes both fed `toolExecutionNotifications`, and for a
  CLI-built report the two sources fully overlap, so every diagnostic appeared
  twice. Deduped on `(level, commit, message)` *with multiplicity*, so a
  hand-built report carrying genuinely distinct aggregates keeps them.
- **`get_option_value` resolves the owning pool per descriptor kind.** The
  default-pool hop assumed `desc.file`, which `FileDescriptor` and
  `EnumValueDescriptor` do not expose under the **upb** backend — the default —
  so both raised `AttributeError` while the module docstring listed them as
  supported. Resolution now tries `.file`, then `.pool`, then `.type.file.pool`.
  (Pure-Python protobuf was unaffected, which is why it went unnoticed.)
- **`protokit diff --proto-path` outside the `--proto` flag group is now a usage
  error** instead of being silently accepted and ignored.
- **`compat --range` endpoint resolution goes through the shared git helper**
  rather than an inline `subprocess` call, so it inherits the locale forcing and
  error classification every other git call already had. New public
  `protokit.schema.git.resolve_ref_sha`.
- **Documentation corrections (no behaviour change):** the SARIF docstrings no
  longer claim warnings land in `toolConfigurationNotifications` (they join
  errors in `toolExecutionNotifications`, tagged `level: "warning"`); the lint
  epilog no longer advertises a `--no-builtin-rules --enable-rule` workflow that
  always exits 2 (`--enable-rule` does not *load* rules — a pack is required);
  the wire walker's varint comments no longer claim coverage of an unreachable
  guard arm; and `register_field_rule` / `register_message_rule` now state the
  **path-independence contract** — the engine visits each `(old, new)` type pair
  once and *replays* those findings at every other referencing path with the
  prefix rewritten, so plugin logic and message text must not depend on the path
  they were first computed at.

### Changed
- **Internal: the unmodeled-byte fidelity measurement moved to a shared seam**
  (`protokit.storage._fidelity_probe.unmodeled_byte_delta`) so both the columnar
  sink and `forensics match` import one named function. Behavior-preserving —
  `protokit.storage._columnar._unmodeled_byte_delta` still resolves it.
- **Internal: `reserved_field_reused` now reads reserved ranges and names in one
  `CopyToProto` roundtrip** instead of two, halving the descriptor serialization
  cost of the rule on every message pair.


## 0.14.0 — 2026-06-24

### Added
- **A structural fidelity oracle for declared proto2 extensions (columnar v2).**
  The columnar path now detects, once per conversion at bind time, declared
  proto2 extensions `ptars` drops from the Arrow schema — a loss the v1
  per-record probe is structurally blind to (a declared extension reads into
  `Extensions[...]` with an empty unknown-field set). It rides the existing
  `--fidelity ignore | warn | error` knob and is surfaced on `FidelityReport`
  through a new `dropped_extensions` tuple. Under `error` it fails fast at bind —
  before any record is read or the writer opens — so a structural drop pre-empts
  both decode faults and the per-record signal; the CLI prints a distinct stderr
  line for it. `FidelityReport.dropped_extensions`,
  `FidelityError.dropped_extensions`, and a composed `FidelityError.summary`
  (a one-line statement of which signal(s) fired) are additive (existing
  construction is unchanged).
- **`to_arrow_batches` gains a `fidelity=` parameter and surfaces the report.**
  The batches API now carries the same fidelity signal as `to_parquet`: it
  returns an iterable result exposing `.report` (a `FidelityReport`) after full
  consumption. The structural signal fails fast on the first `next()` under
  `error`; the per-record signal is reported, never raised mid-stream. Reading
  `.report` before exhaustion or after a mid-stream abort raises `RuntimeError`.
  The default is `warn` (matching `to_parquet`); pass `fidelity='ignore'` to opt
  out of all measurement.

### Changed — BREAKING
- **`to_arrow_batches` returns an `_ArrowBatchStream` wrapper, not a bare
  generator.** The common patterns stay runtime-compatible — `for batch in ...`,
  `list(...)`, `next(...)`, and `.close()` all work unchanged, and the wrapper is
  a valid `Iterator[pa.RecordBatch]`. But the returned value is no longer a
  generator and its annotated return type changed, so code that depends on
  generator identity — `inspect.isgenerator(...)`, `isinstance(..., GeneratorType)`,
  or the generator-only `.send()` / `.throw()` — breaks.
- **`to_arrow_batches` now measures fidelity by default.** v0.13.0 had no
  `fidelity` parameter and did no measurement; callers that omit `fidelity=` now
  run the per-record probe and the bind-time structural oracle on iteration —
  added per-record cost (the same `ByteSize`-based probe the Parquet path
  benchmarks at ~1.63×) and, under the `warn` default, a surfaced `.report`
  rather than silence. Pass `fidelity='ignore'` to restore the v0.13.0
  no-measurement behaviour.

### Fixed
- **Corrected the group-field framing in the columnar fidelity docs.** A proto2
  group is *not* a silent structural drop (the v1 learnings called it the "same
  class" as a declared extension): `ptars` emits a column for it, and a
  *populated* group raises a decode `ValueError` instead — a separate,
  pre-existing decode-robustness gap. The structural oracle covers declared
  extensions only.

## 0.13.0 — 2026-06-17

### Added
- **The columnar/Parquet path rejects recursive proto schemas up front.** A
  message type that references itself — directly, mutually, or through
  map / group / oneof message fields — has no finite Arrow/Parquet
  representation. A descriptor pre-flight now detects the cycle before the
  conversion backend is invoked and raises a typed, catchable error naming the
  cycle: `RecursiveSchemaError` for user-authored recursion and
  `UnsupportedWktError` for the recursive `google.protobuf.Struct`/`Value`/
  `ListValue` family (`protokit.storage` exports both). Non-recursive
  well-known types (`Timestamp`, `Any`, `Duration`, `FieldMask`, wrappers) are
  unaffected and convert as before.
- **A columnar/Parquet fidelity signal surfaces unmodeled wire data.** The
  conversion now detects, per record, when a message carried wire data the
  supplied descriptor does not model — a proto2 out-of-range closed-enum value
  (which a protobuf reader relegates to unknown fields but `ptars` surfaces as a
  raw int) or an undeclared unknown/extension field (dropped from the output).
  A graduated `--fidelity` policy (`ignore` | `warn` | `error`, default `warn`)
  governs it, exposed on the CLI and as the `fidelity=` keyword on `to_parquet`:
  `warn` writes the file and prints a one-line count, `error` fails the
  conversion (`exit 2`, all-or-nothing, nothing written), `ignore` skips the
  per-record probe. `protokit.storage` exports the new `FidelityReport` result
  and `FidelityError`. Declared proto2 extensions and group fields are a
  documented blind spot — the unknown-field signal does not see them.

### Changed — BREAKING
- **`to_parquet` now returns a `FidelityReport`, not a bare `int`.** The row
  count moves to `report.rows`; the report also carries the fidelity signal
  (`measured`, `unmodeled_records`, `unmodeled_bytes`). Callers that used the
  former `int` return must read `.rows`. `to_arrow_batches` is unchanged.

### Changed
- **Bumped the buf parity reference from `v1.69.0` to `v1.70.0` (#16).** The
  pinned BASIC-rule parity baseline (`_BUF_PARITY_PIN`, surfaced in
  `protokit lint --version` and exercised by the CI parity job) now tracks
  buf v1.70.0. v1.70.0 changed only the `PROTOVALIDATE` lint rule, which is
  outside protokit's 26-rule BASIC parity surface — no rule mappings,
  fixtures, or divergence annotations change.

### Fixed
- **Recursive proto schemas no longer crash the columnar/Parquet path.**
  Converting a self-referential message type — or one embedding the recursive
  well-known types `google.protobuf.Struct`/`Value`/`ListValue` — previously
  segfaulted the whole process inside the ptars backend (exit 139), bypassing
  every Python guard and orphaning the `.partial` temp file. The new
  descriptor pre-flight (above) turns this into a clean `exit 2` with no
  partial file left behind, restoring the documented all-or-nothing contract.
  Not a breaking change: input that crashed now raises a catchable error.

## 0.12.0 — 2026-06-10

### Added
- **`protokit storage scan --format parquet` — typed Parquet output from the
  CLI (#24).** `scan` gains `parquet` as a `--format` value with a required
  `-o`/`--output PATH`, converting records straight proto→Arrow→Parquet
  through the shipped columnar path (the optional `protokit[parquet]` extra)
  with no JSON intermediate. Full-record only: every field of the resolved
  type maps to a column from the descriptor-derived schema; an empty result
  still writes a valid zero-row file with the full schema; `--where` composes
  (only matching records are converted). The output contract is
  all-or-nothing with an atomic publish: conversion writes a uniquely named
  dot-prefixed `.partial` sibling temp and renames it onto `-o` only after a
  complete, fault-free scan — on any fault the command exits 2 reporting the
  fault count and first fault location, no output file is left behind, and a
  pre-existing `-o` file is preserved (overwritten only by a complete
  result). Misuse is rejected up front (exit 2, before any record is read):
  `--format parquet` without `-o`, `-o` without parquet, `-o -`,
  `--on-error skip|warn` (a tolerant mode could silently write a file that
  under-represents the input), `--fields` / `--explicit-defaults`
  (full-record only; the JSON-only guard now rejects every non-JSON format),
  and env-sourced `PROTOKIT_FORMAT=parquet` (file-writing output must be
  explicit on the command line; `head` keeps the two-value format choice,
  `count` has none; `-o` colliding with the input or schema file is rejected
  too — the publish step would otherwise replace the just-read input).
  Success prints one stderr summary (`wrote N rows to PATH`) and keeps stdout
  clean. Parquet values are Arrow-native by design — bytes → binary, enums →
  int32, timestamps at microsecond resolution — diverging from the JSON
  view's encodings. Library change in support: `IncompleteScanError` now
  carries the collected `FrameError`s verbatim (`faults`, alongside the
  backward-compatible `fault_count`) so fault locations are reportable.

### Changed — BREAKING
- **`IncompleteScanError` constructor signature.**
  `IncompleteScanError(fault_count: int)` is replaced by
  `IncompleteScanError(faults: tuple[FrameError, ...])` — the error now
  carries the collected faults verbatim. Consumers that construct the
  exception directly (e.g. test doubles) must update the call site. Read-only
  consumers are unaffected: catching the error and reading `fault_count`
  (preserved as `len(faults)`) and the message shape work unchanged.

## 0.11.0 — 2026-06-09

### Added
- **Expressive message matchers + comparison parity (`protokit.message`).** A
  framework-agnostic test-assertion layer over the differ: `proto_match(actual,
  expected, *, partial=, as_set=, ignore=, presence=, approx=)` (single-call)
  and `expect_proto(expected).partially().as_set("items").ignoring(pred)
  .approximately(...).matches(actual)` (fluent) raise `AssertionError` with the
  existing per-field diff on mismatch. The same policy is exposed as a
  `hamcrest.BaseMatcher` via `equals_proto(...)` behind a new optional
  `protokit[hamcrest]` extra (used as `assert_that(actual, equals_proto(...))`),
  and as a `proto_matcher` pytest fixture; the bare `assert msg1 == msg2`
  rich-diff rendering gains presentation-only config. Backing the matcher, the
  `MessageDifferencer` engine gains five opt-in, additive capabilities, all
  targeted by one unified field selector (a dotted path **or** a
  `(FieldDescriptor, path)` predicate): partial / sub-shape scope
  (`set_partial()` — only fields present on the expected side are compared);
  keyless set comparison for repeated fields (`treat_as_set(selector)` —
  order-independent multiset, distinct from keyed `treat_as_map`);
  predicate-based field ignore (`ignore_fields(...)` now also accepts a
  predicate); EQUAL vs EQUIVALENT presence (`set_message_field_comparison(...)`);
  and selective per-field float tolerance (`set_float_comparison(..., selector=)`
  overlay). New public surface: `proto_match`, `expect_proto`, `MatchPolicy`,
  `Approx`, `MatcherError`, `equals_proto`, `HamcrestExtraNotInstalledError`,
  `MessageFieldComparison`. The CLI matcher surface is a separate later effort.
  **Behavior note:** the default `EQUIVALENT` presence mode now treats a
  presence-bearing field set to its *default value* as equal to an unset field
  (previously a presence difference); a non-default value vs unset is unchanged.
  Opt into `MessageFieldComparison.EQUAL` for strict set-vs-unset presence.

## 0.10.0 — 2026-06-07

### Added
- **`protokit storage` field selection (`--fields`) + dense full-record JSON
  (`--explicit-defaults`) (PR2).** `protokit storage scan` / `head` (not `count`)
  gain `--fields a,b.c` — a comma-separated list of dotted field paths that emits
  a *faithful nested view* of just the named fields with **snake_case** keys (the
  keys match the paths you typed). Faithfulness is split by presence class:
  **no-presence fields** (implicit proto3 scalars, repeated, map, enum) are shown
  at their default when defaulted — so `--fields error_code` emits
  `{"error_code": 0}` rather than dropping the field — while **presence-bearing
  fields** (proto3 `optional`, `oneof` members, singular submessages) are shown
  only when actually set and are never fabricated. Selecting a whole submessage
  (`--fields header`) emits a dense-filled nested object (every no-presence
  sub-field at its default), not a sparse echo, and the same rule applies
  recursively; leaf values reuse proto's JSON type-mapping (enums by name, int64
  as string, bytes as base64). A path may name a scalar, a whole singular
  submessage, a whole repeated/map field, or a `oneof` member, but may not descend
  into repeated/map elements (rejected up front, exit 2). `--fields` composes with
  `--where` (the predicate runs on the full message first, so it may reference
  unselected fields); under `--format human` the view renders as `path: value`
  lines. A new `--explicit-defaults` flag (**JSON only**) makes a *full* record
  dense — every no-presence field filled at its default, presence-bearing fields
  still by presence — keeping **camelCase** keys as a density variant of the
  default `--format json`; under `--format human` it is a clean error (exit 2).
  The snake_case-vs-camelCase split is deliberate: `--fields` matches the dotted
  paths, `--explicit-defaults` stays byte-aligned with the plain JSON it densifies.
  `--fields` and `--explicit-defaults` are mutually exclusive (clean error, exit
  2). New public library surface: `protokit.storage.project(message, selection) ->
  dict` (the render-time projection that produces the faithful view; the
  `selection` is compiled against a message descriptor) and the typed
  `protokit.storage.FieldSelectionError`. The scan engine is unchanged —
  selection/projection is a render-layer concern.
- **`protokit storage` columnar / Parquet output (PR3).** New optional
  `protokit[parquet]` extra (Rust-backed [ptars](https://github.com/0x26res/ptars)
  + pyarrow) adds a **library-first** proto→Arrow→Parquet path that consumes the
  existing `scan()` stream and skips the proto→JSON→Parquet double-encode. Two
  public functions: `protokit.storage.to_arrow_batches(source, registry, *,
  stream_id, ...)` yields bounded Apache Arrow `RecordBatch`es (peak memory
  O(batch)), and `protokit.storage.to_parquet(source, registry, destination, *,
  stream_id, ...)` streams one row group per batch to a Parquet file. The entry
  points own scan construction (`on_error='collect'` hard-wired): a scan that hits
  any record fault fails loud and discards the partial file rather than writing a
  complete-looking Parquet over a truncated scan, and an empty result still writes
  a valid zero-row Parquet carrying the full descriptor-derived schema. v1 converts
  a single message type per pass (a record of a different type raises
  `SchemaMismatchError`); value mapping is Arrow-native (bytes→binary, enum→int,
  well-known types like `Timestamp` map correctly on the engine's isolated
  descriptor pools), `oneof` arms become independent nullable columns, and
  `Any`/`Struct` map to lossless structs. Using the API without the extra raises
  `protokit.storage.ParquetExtraNotInstalledError` (naming the install), never a
  raw `ImportError`. New typed exceptions: `ParquetExtraNotInstalledError`,
  `SchemaMismatchError`, `UnknownStreamError`, `HandlerBuildError`,
  `IncompleteScanError`. The CLI
  `--format parquet` flag is a separate later effort; the scan engine is unchanged.

## 0.9.0 — 2026-05-31

### Changed — BREAKING — message differ left/right value terminology

- Renamed `Difference.old_value`/`new_value` → `left_value`/`right_value` in the
  message differ. The two compared messages are not a before/after pair, so the
  value pair now matches the dataclass's other `left_*`/`right_*` fields, the
  rule context (`ctx.left_value`), and the CLI (`--left-*`). `old_value`/
  `new_value` remain as deprecated read-only property aliases that emit
  `UserWarning`; removed in protokit 1.0.
- **BREAKING (construction):** `Difference(old_value=..., new_value=...)` is no
  longer accepted and raises `TypeError` immediately — there is no deprecation
  window for *constructing* with the old kwargs (only *reading* the old
  attribute names is aliased). Use `left_value=`/`right_value=`. This is
  asymmetric with the read aliases by design: `Difference` is an output type the
  differ produces, and the audit found no callers that hand-build it.
- **Strict-warnings note:** reading the deprecated `diff.old_value`/`new_value`
  emits a `UserWarning`. Under `warnings.simplefilter("error")` (a strict CI
  warnings policy) or inside a broad `except Exception`, that read now *raises*
  where it previously returned a value. Migrate to `left_value`/`right_value`.
- `protokit diff --format json` now emits `left_value`/`right_value`;
  `old_value`/`new_value` are retained as deprecated duplicate keys, removed in
  protokit 1.0. The output gains a top-level `schema_version` field (`"0.1"`) so
  consumers can detect the shape change programmatically; it bumps when the
  deprecated keys are dropped at 1.0. The JSON object is open/additive —
  consumers should ignore unknown keys rather than validate a closed set.
- Schema compatibility (`protokit compat`) keeps `old`/`new` unchanged — it is a
  directional before→after version check where `old`/`new` is semantically
  correct. The diff-vs-compat terminology split is intentional and documented.
- Fixed a stale README JSON example that showed a `"warnings"` key; the diff JSON
  emits `"diagnostics"`.

### Added
- **`protokit.storage` — schema-aware scan/filter engine for protobuf data at
  rest (API-only, PR1).** `scan(source, registry, *, predicate, on_error)`
  routes each `(stream_id, record_bytes)` record to its stream's **isolated**
  descriptor pool, parses it, and yields a tagged
  `ScanRecord(stream_id, record_index, message)`. A `Source` is any iterable of
  `(stream_id, bytes | memoryview)` — a `memoryview` from a C++ buffer is a
  first-class record, not just files. `StreamRegistry.register_stream` resolves
  each stream's schema up front (`FileDescriptorSetSchema`, or the channelized
  `EmbeddedSchema`) into an isolated pool, so concurrent streams may hold
  conflicting versions of the same fully-qualified type without collision.
  `on_error` is fail-loud by default (`raise`); `skip` / `collect` are opt-in
  and never produce silent partial results — `ScanResult.errors` is withheld
  (raises `RuntimeError`) until the scan runs to completion. Two reference
  adapters ship in `protokit.storage.sources`: `length_delimited`
  (varint-prefixed file frames) and `per_message_view` (the pybind11 per-message
  `memoryview` source). The raw record bytes are parsed inside a confined step
  and never retained (upb arena copy), with a defensive `bytes()` boundary so an
  invalid/released view fails catchably rather than crashing the process.
  Projection and columnar sinks are deferred to a follow-up PR.
- **`protokit storage` CLI + `.proto` schema source + `on_error='route'` (PR1.5).**
  A command line over the scan engine — `protokit storage scan` / `head` /
  `count` — reads a file of length-delimited frames, resolves the message type
  via `--desc` (a `FileDescriptorSet`) or `--proto` (compiled, with
  `--proto-path`/`-I`) + `--type` (alias `--message-type`), optionally filters
  with the minimal `--where` grammar (`path == scalar` / `!=` / `has:path`;
  richer expressions are rejected with a pointer at the Python `predicate=` API),
  and dumps (`--format human`/`json`), heads (`-n`), or counts (`--quiet` adds a
  grep-like `1`=no-match exit). `--on-error` is `raise` (default), `skip`, or
  `warn` (report each fault to stderr and continue). Exit `0`/`2` (`2` = bad
  flag, unresolved schema, malformed `--where`, or a data fault under `raise`).
  New public surface: `on_error='route'` + an `error_sink` callback on `scan()`
  (a strictly non-breaking widening — a raising sink propagates, and
  `ScanResult.errors` raises under `route`); `ProtoFileSchema` (compiles `.proto`
  via the non-exiting compile path; never `SystemExit`); and the typed
  `SchemaCompileError` / `WhereError` exceptions. Cross-channel correlation
  (multi-stream scan) remains a library capability; the CLI is single-stream.

## 0.8.0 — 2026-05-28 (and earlier — cumulative pre-fold record)

> This section is the cumulative changelog for every release through 0.8.0,
> preserved verbatim from the pre-0.9.0 `## Unreleased` accumulation. Per-release
> subsections below carry their own version markers (`### D7 … (0.8.0)`,
> `### 0.7.2 …`, `### D6a … (0.2.0)`, etc.). From 0.9.0 onward, each delivery is
> folded into its own `## <version>` section at release time.

### Added
- `protokit.schema` — descriptor-level compatibility checker with 17 built-in
  rules, four compatibility profiles (`WIRE`, `CONSUMER_SAFE`,
  `PRODUCER_SAFE`, `STRICT`), and a pluggable rule API.
- `protokit compat` CLI subcommand for schema compatibility checks.
- `protokit.schema.SchemaChecker` engine, `CompatibilityPolicy` for
  reusable configuration bundles, and `FieldRuleContext` /
  `MessageRuleContext` for emit-style plugins.
- Rule-pack loading via `SchemaChecker.load_rule_pack(module)` and the
  CLI `--rule-pack MODULE` flag. Rule packs are plain Python modules
  exposing a `RULES = [(rule_id, fn), ...]` list.
- **`protokit.formatters` — pluggable output formatter system** spanning
  both CLIs. Four `FormatterKind` values (`DIFF`, `COMPAT`,
  `COMPAT_HISTORY`, `COMPAT_BISECT`); user packs register via
  `register_formatter(name, fn, *, kind)` or the CLI's
  `--formatter-module MODULE` (repeatable, mirrors `--rule-pack`).
  Built-in names (`human`, `json`, `junit`, `sarif`) are reserved
  against override.
- **JUnit XML built-ins** for every kind. `protokit diff --format junit`
  uses a binary-result single-testcase pattern (one assertion per
  comparison); `protokit compat {check,history,bisect,ci} --format junit`
  uses per-finding testcases. Output validates against the Apache Ant
  reference JUnit xsd consumed by Jenkins, GitLab, GitHub Actions
  test-result actions, CircleCI, and TeamCity.
- **SARIF 2.1.0 built-ins** for every compat kind (`COMPAT`,
  `COMPAT_HISTORY`, `COMPAT_BISECT`) — consumable by GitHub Code
  Scanning, GitLab security dashboards, and any OASIS SARIF
  consumer. Severity mapping: WIRE+SEMANTIC → `"error"`, POLICY →
  `"warning"`. Aggregate kinds attach `partialFingerprints.commit`
  for per-commit grouping. SARIF for the DIFF kind is intentionally
  omitted — message diffs don't fit SARIF's rule/result model.
- `protokit.schema.HistoryReport`, `protokit.schema.BisectReport`,
  `protokit.schema.HistoryEntry`, and `protokit.schema.CommitDiagnostic`
  promoted to public dataclasses. `protokit.schema.Diagnostic` now
  re-exported as well.
- `protokit.schema.git.commit_subject(ref)` helper.
- `examples/custom_formatter.py` Slack-summary demo for the
  pluggable formatter API.
- pytest-based test coverage: 700+ tests including formatter
  registry semantics, built-in coverage, JUnit xsd validation, SARIF
  schema validation, CLI dispatch, two-phase pack rollback, formatter
  exception fail-fast, and the stdout-write guard.

#### Schema linting (D1–D5)

- **`protokit lint` subcommand** — descriptor-level lint runner over
  `.proto` sources or pre-built `FileDescriptorSet` binaries. D1
  landed the engine + cold-import contract; D2 shipped the canonical
  `naming` rule pack (AIP-122 snake_case canary); D3 ratcheted the
  rule-emission contract with the structured `LintRuntimeWarning`
  carrier (`rule_exception`, `unloaded_rule` categories); D5 lands
  the pyproject configuration substrate, file-level exclusion,
  cross-formatter render parity, and the perf-smoke canary.
- **`[tool.protokit.lint]` pyproject table** — auto-discovered by
  walking up from the CWD to the first `.git` directory or file
  (worktree-safe per KTD-7). Recognized keys: `profile` (string or
  list), `exclude` (list of gitignore-style globs), `min_severity`
  (`"info"` / `"warning"` / `"error"`), `max_warnings` (int),
  `format` (formatter name). Unknown keys and type mismatches
  produce a hard exit-2 error naming the recognized keys; list-
  valued keys reject heterogeneous arrays per KTD-5.
- **`--config PATH` / `--no-config`** — pin a specific config file
  or skip pyproject reading entirely. Mutually exclusive at parse
  time. `--config` is strict (missing/unreadable/table-absent/
  invalid-TOML all exit 2 with newline-sanitized stderr); the
  default walk-up is silent-fallback when no `[tool.protokit.lint]`
  table is found.
- **`--exclude PATTERN` (repeatable) / `--no-exclude`** — gitignore-
  style glob exclusion of input files matched against
  `FileDescriptorProto.name`. CLI `--exclude` patterns append to
  the pyproject `exclude` list per R13; `--no-exclude` clears the
  resolved exclude list (CLI + pyproject) at apply-time. When the
  resolved exclude drops every file, a structured
  `LintRuntimeWarning(category="all_files_excluded")` fires and
  `engine.run` short-circuits (no point walking zero files per
  KTD-4).
- **Source-attributed `min_severity_relaxed` warning** — when the
  resolved `min_severity` relaxes the composed profile floor, a
  structured `LintRuntimeWarning(category="min_severity_relaxed")`
  fires post-`engine.run`. The message attributes the source: CLI
  flag, pyproject key, or "both" with the pyproject value carried
  in the message for triage. Replaces the previous unstructured
  stderr breadcrumb.
- **Cross-formatter `LintRuntimeWarning` render parity** — all
  four current categories (`rule_exception`, `unloaded_rule`,
  `min_severity_relaxed`, `all_files_excluded`) render in all four
  built-in formatters: `lint_human` stderr envelope, `lint_json`
  `runtime_warnings` array, `lint_junit` `<system-out>` lines,
  `lint_sarif` `runs[].properties.runtime_warnings` array. Closes
  the D3-era silent-warning regression in three of four formatters.
- **`tests/schema/lint/test_perf_smoke.py`** — catastrophic-regression
  canary on `linux + py3.12` cells. Synthetic 50 files × 20 messages
  × 10 fields = 10,000 fields; threshold loose by design (smoke,
  not benchmark). Skipped via `@pytest.mark.skipif` on other cells;
  the companion `test_perf_smoke_coverage.py` parses
  `.github/workflows/ci.yml` to verify the matrix contains at least
  one predicate-matching cell (fail-closed per KTD-3).
- **`slow` pytest marker** — registered in `pyproject.toml`. The
  D5 perf smoke is the only current consumer; future slow tests
  can join via the same marker. `pytest -m "not slow"` excludes
  them from fast-iteration loops.
- **New deps**: `tomli >= 2.0, < 3` (py<3.11 only; py3.11+ uses
  stdlib `tomllib`) for `[tool.protokit.lint]` parsing; `pathspec
  >= 0.12, < 2` for gitignore-style glob matching. Dev-dep
  additions: `PyYAML >= 6.0, < 7` and `types-PyYAML` for the perf-
  smoke coverage meta-test (uses `yaml.safe_load` exclusively per
  KTD-3 security posture).

### Changed
- `--format` on every CLI subcommand is now a free-form string instead
  of a fixed `click.Choice`. Unknown values exit 2 with the available
  formatter list for the subcommand's kind. Case-insensitivity from
  the prior `Choice(..., case_sensitive=False)` is preserved.
- `--quiet` mutual-exclusion widened: previously rejected
  `--format json` only; now rejects every non-`human` formatter
  (junit, sarif, custom packs) so structured output is never
  silently swallowed.
- **Error message wording** for two existing rejections changed.
  Exit codes are unchanged (still 2 for both), but CI scripts that
  parse stderr text need updating:
  - Unknown `--format`: was Click's auto `"Invalid value for '--format':
    'X' is not 'human' or 'json'"`, now `"unknown formatter 'X'.
    Available for {KIND}: human, json, junit, sarif"`.
  - `--quiet --format json`: was `"--quiet and --format json are
    mutually exclusive"`, now `"--quiet is incompatible with structured
    output format 'X'. Drop --quiet, or pick --format human"`.
  - Built-in formatter shadowing via `--formatter-module` now reports
    `"formatter pack 'X' conflicts with a reserved built-in name: ..."`
    (distinct prefix from the generic `"failed to load formatter pack"`).
- `protokit.schema.Diagnostic` is now exported from
  `protokit.schema.__all__` (was importable only via the
  `protokit.message` path).

### Changed — BREAKING
- **Distribution name renamed** from `proto-differ` to `protokit`.
- **Import root renamed** from `proto_differ` to `protokit`. The
  top-level package is now intentionally empty — import from the two
  subpackages directly:
  - `proto_differ.*` → `protokit.message.*`
  - (no `protokit` top-level re-exports; explicit namespacing only)
- **CLI entry point renamed** from `pbdiff` to `protokit`, now with
  subcommands:
  - `pbdiff [args]` → `protokit diff [args]`
  - `protokit compat [args]` — new schema compatibility command.
- **pytest plugin import path** changed:
  - `from proto_differ.pytest_plugin import pytest_assertrepr_compare`
    → `from protokit.message.pytest_plugin import pytest_assertrepr_compare`

There is no compatibility shim — existing imports must be updated.
The rename lands as a single breaking change on the path to 0.2.

### BREAKING (D5 U3 — `protokit lint` runtime warnings)

- `LintRuntimeWarning.rule_id` widened from `str` to `str | None`
  (D5 U3). Engine-emitted categories (`rule_exception`,
  `unloaded_rule`) continue to populate a non-`None` string at every
  emit site. CLI-emitted categories — `all_files_excluded` (D5 U3,
  fires when `--exclude` / `[tool.protokit.lint] exclude` drops every
  input file) and `min_severity_relaxed` (D5 U4, fires when the
  resolved `min_severity` relaxes the composed profile floor) —
  populate `rule_id=None` because they are not scoped to a single
  rule.
- **JSON wire format**: `report.runtime_warnings[*].rule_id` is now
  `null`-capable. Consumers strictly typing this field as `string`
  must accept `null` or `Optional<string>`.
- **Python API**: code iterating `w.rule_id.upper()` or
  `w.rule_id.startswith(...)` on the new categories raises
  `AttributeError`. Branch on `w.category` first, then narrow:
  ```python
  if w.category in ("rule_exception", "unloaded_rule"):
      assert w.rule_id is not None  # mypy-strict narrowing
      ...use w.rule_id as str...
  ```
  Mirrors the existing `descriptor_path` / `exception_type` narrowing
  pattern in `LintRuntimeWarning`'s docstring.
- **`LintRuntimeWarning.category` Literal** widened from 2 values
  (`"rule_exception"`, `"unloaded_rule"`) to 4 (adds
  `"min_severity_relaxed"`, `"all_files_excluded"`). Exhaustive
  `match`/`if-elif` with `assert_never()` arms require an additional
  branch.

**Migration recipes (D5 U6 fold-in).** Concrete before/after for
each consumer type:

*JSON consumer migration.* The shape of
`report.runtime_warnings[*]` changed only in the `rule_id` field:
it is now `string | null`. When `rule_id` is `null`, the `category`
field tells you the source — `"min_severity_relaxed"` means
pyproject or CLI relaxed the profile floor; `"all_files_excluded"`
means no files survived `--exclude` / `[tool.protokit.lint] exclude`
filtering. Code that previously did:

```python
for w in parsed["runtime_warnings"]:
    print(w["rule_id"].upper())  # AttributeError on None
```

becomes:

```python
for w in parsed["runtime_warnings"]:
    if w["rule_id"] is not None:
        print(w["rule_id"].upper())
    else:
        # rule_id-less category — branch on w["category"] for triage
        print(f"[{w['category']}] {w['message']}")
```

*SARIF consumer migration.* Read
`runs[].properties.runtime_warnings` in addition to the existing
`runs[].invocations[].toolExecutionNotifications` array. The two
arrays carry disjoint event sets — `toolExecutionNotifications`
remains compile-stage diagnostics only (per KTD-1); the new
`runs[].properties.runtime_warnings` array carries
`LintRuntimeWarning` events. Each entry has shape:

```json
{
  "level": "warning",
  "message": {"text": "<warning message>"},
  "properties": {
    "category": "<one of the four categories>",
    "subcategory": "runtime"
  }
}
```

No `descriptor.id` is emitted (per KTD-1) — categorization travels
via `properties.category`. SARIF consumers wanting a unified
warning stream should union the two channels on the client side.
The `runs[].properties` block is **omitted entirely** on clean
runs (zero runtime warnings); existing pre-U5 SARIF documents are
byte-for-byte unchanged when no warnings fire.

*Python API consumer migration.* Add a `None` branch when
narrowing `LintRuntimeWarning.rule_id`. The mypy-strict pattern
mirrors the existing `descriptor_path` / `exception_type`
narrowing in `LintRuntimeWarning`'s docstring:

```python
def handle(w: LintRuntimeWarning) -> None:
    if w.category in ("rule_exception", "unloaded_rule"):
        assert w.rule_id is not None  # mypy-strict narrowing
        process_rule_scoped_warning(w.rule_id, w.message)
    else:
        # category in ("min_severity_relaxed", "all_files_excluded")
        # rule_id is None; warning is global, not rule-scoped
        process_global_warning(w.category, w.message)
```

Exhaustive `match`/`if-elif` arms with `assert_never()` also
require an additional branch — the `category` Literal widened
from 2 values to 4 (`"rule_exception"`, `"unloaded_rule"`,
`"min_severity_relaxed"`, `"all_files_excluded"`).

### BREAKING (D5 U4 — `protokit lint` stderr wire format)

D5 U4 routes all runtime warnings through structured emission. The
following stderr patterns are no longer produced; consumers that
grep stderr must switch to the structured channel until D5 U5
restores a human-format hook.

- **`warning[lint-runtime]:` stderr prefix removed.** The stderr
  loop that mirrored every `LintRuntimeWarning` as
  `warning[lint-runtime]: <category>: <message>` was deleted.
  Runtime warnings now travel exclusively in
  `LintReport.runtime_warnings` and surface only through the machine
  formatters (`--format=json` / `--format=junit` / `--format=sarif`).
  Five patterns disappeared from stderr in one cut:
  `warning[lint-runtime]: rule_exception: ...`,
  `warning[lint-runtime]: unloaded_rule: ...`,
  `warning[lint-runtime]: all_files_excluded: ...`,
  `protokit lint: --min-severity=... relaxes profile floor ...`, and
  `protokit lint: [tool.protokit.lint] min_severity=... relaxes
  profile floor ...`. CI scripts pinned to any of these prefixes
  will silently stop matching.
- **`min_severity_relaxed` message format changed.** The U2
  breadcrumb was prefixed with `protokit lint: `. The U4 structured
  message drops that prefix and starts directly with the source
  attribution: `--min-severity=warning relaxes profile floor from
  error to warning` (CLI-source),
  `[tool.protokit.lint] min_severity=warning relaxes profile floor
  from error to warning` (pyproject-source), or the CLI form with
  `(overriding pyproject min_severity=info)` appended (both-source).
  Read via `parsed["runtime_warnings"][i]["message"]` in
  `--format=json`.
- **`all_files_excluded` message format changed.** The U3 message
  read `all N input file(s) excluded by patterns: PATTERN_LIST`.
  U4 attributes the source: `all N input file(s) excluded by
  --exclude patterns: ...` (CLI-only),
  `all N input file(s) excluded by [tool.protokit.lint] exclude
  patterns: ...` (pyproject-only), or
  `all N input file(s) excluded by --exclude and
  [tool.protokit.lint] exclude patterns: ...` (both). Consumers
  matching the substring `excluded by patterns:` no longer match.
- **`--format=human` regression window (U4 → U5).** The U4 → U5
  window in which `--format=human` (the default) surfaced zero
  runtime warnings is now CLOSED — see the "BREAKING (D5 U5)"
  entry below for the restored envelope shape. Until U5 shipped,
  `--format=human` consumers had to fall back to `--format=json`
  to observe runtime warnings; that fallback is no longer required
  for visibility, though it remains the right choice for full-fidelity
  machine consumption (the human hook truncates per-category above
  an internal threshold; see U5 entry).

  **Migration recipe (human-format CI, transitional):** during the
  U4-only window CI scripts replaced `protokit lint <args>` with
  `protokit lint --format=json <args> | jq '.runtime_warnings'`,
  or set `format = "json"` in `[tool.protokit.lint]` and parsed
  the emitted JSON. Reverting to `--format=human` once U5 shipped
  restores stderr emission under the NEW envelope shape — see U5
  entry for the new prefix.

### BREAKING (D5 U5 — `protokit lint` cross-formatter runtime-warning surfaces)

D5 U5 materializes three consumer-visible wire-format surfaces. The
agent-native `--format=json` channel is unchanged. Each new surface
is additive at the document level but introduces a new shape
consumers may need to parse:

- **`--format=human` stderr envelope restored.** The U4→U5 silent
  window for `--format=human` is closed. Runtime warnings now
  emit to stderr as:

      protokit lint: warning [<category>]: <message>

  This is a NEW shape — distinct from both the U3-era
  `warning[lint-runtime]: <category>: <message>` (REMOVED in U4)
  and the U2-era `protokit lint: <bare-message>` breadcrumb
  (REMOVED in U4). CI scripts grepping `protokit lint: warning [`
  match. The four current categories — `rule_exception`,
  `unloaded_rule`, `min_severity_relaxed`, `all_files_excluded` —
  all render under this envelope. The hook is NOT gated by
  `--quiet` (KTD-6); only stdout findings are. To suppress
  stderr warnings, route them through `--format=json` instead.

  **Summarization above per-category threshold.** When a single
  category produces more than an internal threshold of warnings
  (currently 5; module-level constant `_LINT_HUMAN_SUMMARIZATION_THRESHOLD`),
  the human hook emits the first `<threshold>` individual lines
  then a single collapse line:

      protokit lint: warning [<category>]: ... and <N> more — use --format=json for full details

  Machine formatters (`json` / `junit` / `sarif`) emit ALL warnings
  unconditionally; summarization is human-only. Agents needing
  full fidelity must use `--format=json`.

- **`--format=junit` `<system-out>` dual line format.** The
  testsuite's `<system-out>` body now contains TWO incompatible
  line shapes joined by newlines:

  1. Compile diagnostics (pre-U5; unchanged): `<level> [<category>]: <message>`
  2. Runtime warnings (NEW in U5): `[<category>] <message>`

  Compile diagnostics precede runtime warnings within the block.
  Consumers with a strict prefix regex anchored to the leading
  level token (`^(warning|error|info) \[`) will not match the new
  runtime-warning lines. Two distinguishing tokens:
  compile-diagnostic lines start with a word, runtime-warning
  lines start with `[`.

- **`--format=sarif` `runs[].properties.runtime_warnings` array.**
  SARIF runtime warnings ride on a `propertyBag` extension under
  the run object — INTENTIONALLY separate from the existing
  `runs[].invocations[].toolExecutionNotifications` array (which
  remains compile-stage diagnostics only per KTD-1). Entry shape:

      {
        "level": "warning",
        "message": {"text": "<warning message>"},
        "properties": {
          "category": "<one of the four categories>",
          "subcategory": "runtime"
        }
      }

  No `descriptor.id` is emitted per KTD-1 — categorization
  travels via `properties.category`. SARIF consumers filter
  `properties.subcategory == "runtime"` to get the dedicated
  channel. The `runs[].properties` block is OMITTED entirely on
  clean runs (zero runtime warnings) so existing pre-U5 SARIF
  documents are byte-for-byte unchanged when no warnings fire.

  **Migration recipe (SARIF consumer):** add a second scan of
  `runs[].properties.runtime_warnings` in addition to the existing
  `runs[].invocations[].toolExecutionNotifications` scan. The two
  arrays carry disjoint event sets. If consumers want a unified
  warning stream, union the two channels on the client side.

  **Migration recipe (JUnit consumer):** if scripts parse
  `<system-out>` for warning lines, extend the leading-token
  regex to accept BOTH `^<level> \[<category>\]:` AND
  `^\[<category>\]`. Runtime-warning lines always appear AFTER
  compile-diagnostic lines within the same `<system-out>` body.

  **Migration recipe (human-format consumer):** match the new
  envelope `protokit lint: warning [<category>]:` on stderr. The
  trailing summarization line includes the literal string
  `use --format=json` so a grep-based consumer hitting the
  threshold knows where to find full-fidelity output.

### D7 — Compat plugin-flag rename (0.8.0)

`protokit compat`'s `--rule-pack` flag collided in name with the
`protokit lint --rule-pack` flag added in D3 — they shared a name
across subcommands but loaded different rule systems (compat's are
`FieldPlugin`-shaped via `SchemaChecker.load_rule_pack`; lint's are
`LintRuleSpec`-shaped). D7 renames compat's flag to
`--compat-rule-pack` and keeps the old name as a deprecation alias.
Both flags work today; the legacy name is removed in protokit 1.0.
No behavior change for users who migrate to the new name; no break
for users who don't.

#### Added

- `--compat-rule-pack MODULE` on every sub-subcommand within
  `protokit compat` (`check`, `history`, `bisect`, `ci`). Same
  semantics as the legacy `--rule-pack` (Python module exposing a
  `RULES = [(rule_id, plugin_fn), ...]` list; repeatable; loaded via
  `SchemaChecker.load_rule_pack`). The new name is the canonical
  name going forward and resolves the cross-CLI naming collision
  with `protokit lint --rule-pack` (which retains the unqualified
  name).

#### Deprecated

- `--rule-pack` on `protokit compat {check,history,bisect,ci}` is now
  a deprecation alias for `--compat-rule-pack`. The flag still loads
  packs identically and remains accepted in 0.8.x, but each
  invocation emits a `UserWarning` to stderr:
  `"--rule-pack is deprecated and will be removed in protokit 1.0; use --compat-rule-pack instead."`
  The flag is `hidden=True` in `--help` output to nudge new code
  toward the canonical name.
  - `UserWarning` (not `DeprecationWarning`) is the deliberate class
    choice. `DeprecationWarning` is hidden from CLI users by
    Python's default warning filter, and it gets promoted to an
    exception under `-W error::DeprecationWarning` strict-warning CI
    (which Click traps in its arg-parse pipeline). `UserWarning` is
    visible by default and matches the in-repo precedent at
    `src/protokit/formatters/_registry.py`.
  - The warning fires exactly once per invocation regardless of how
    many times `--rule-pack` is repeated on the command line (Click
    invokes per-option callbacks once per option-collection cycle).
    Mixing the old and new flag names in a single invocation
    accumulates both sets of packs (per Click `multiple=True`
    semantics, not last-wins) and emits exactly one warning.

#### Migration note

Old:

```bash
protokit compat check OLD NEW --type acme.User --rule-pack myorg.proto_rules
```

New:

```bash
protokit compat check OLD NEW --type acme.User --compat-rule-pack myorg.proto_rules
```

Mechanical search-and-replace of the flag name. No changes to the
rule-pack module structure (`RULES = [(rule_id, plugin_fn), ...]`),
no changes to plugin context APIs, no changes to other compat flags
(`--formatter-module`, `--ignore`, `--dedupe-by-type`, `--quiet`,
etc.). `protokit lint --rule-pack` is unchanged — only compat's
flag is renamed.

If you'd rather keep `--rule-pack` working until 1.0, you can — the
deprecation warning is informational, not a CI break. Strict-warning
test environments running `-W error::UserWarning` should wrap legacy
`--rule-pack` invocations in `warnings.catch_warnings()` until the
migration is complete.

#### Test coverage

Three AE-driven tests in `tests/schema/test_cli.py::TestRulePack`
extend the existing class with coverage for the new flag's load path
(`test_compat_rule_pack_loads_pack_no_warning`), the deprecation
warning's exact-token presence
(`test_rule_pack_legacy_emits_user_warning` — asserts `--rule-pack`,
`deprecated`, `1.0`, and `--compat-rule-pack` are all present in the
warning message), and the "exactly one warning when both flags
supplied" semantics (`test_both_flags_accumulate_warn_once`). Three
smoke binding tests in
`tests/schema/test_cli.py::TestCompatRulePackBinding` assert the new
flag is registered on `history`, `bisect`, and `ci` (one test each).
All six tests use `warnings.catch_warnings(record=True) +
warnings.simplefilter("always")` to bypass Python's per-message
warning-dedupe registry, which would otherwise suppress the warning
on second+ invocation in the same test session.

Tag: `v0.8.0`. PyPI: `pip install protokit==0.8.0`.

---

### 0.7.2 — scrub maintainer-side strays from public docs/solutions/

No code change; no behavior change. Removes 27 maintainer-side
learnings from `docs/solutions/` — content about ce:review workflow
meta, CHANGELOG/migration-recipe discipline, delivery-boundary commit
composition, phase-0 brainstorm-verification discipline, plan-review
prior-art audit, pre-release version-bump signaling, fail-closed CI
matrix coverage, public surface DRAFT discipline, PyPI publish
ergonomics, GitHub Actions injection mitigations, and similar
operational discipline. These files were retained in 0.7.0 + 0.7.1 by
the original pre-release cleanup but they are maintainer-side content
irrelevant to library users (they don't describe library behavior,
lint rule design, or anything visible in the public source); they now
live in a private repo. Public `docs/solutions/` retains 81 project-
side learnings about lint rule design, library API, wire format,
debugging patterns, and other content that helps library users.

Git history scrub applied via `git filter-repo --invert-paths`; main
branch + v0.7.0 + v0.7.1 tags force-updated to remove the 27 paths
from all reachable history. 0.7.0 and 0.7.1 sdists on PyPI still
contain the relocated files (PyPI sdists are immutable after
publish) — 0.7.2 is the first version with a clean published
distribution. The relocated paths also disappear from any future
`git clone` checkout.

Tag: `v0.7.2`. PyPI: `pip install protokit==0.7.2`.

---

### 0.7.1 — WKT include-path auto-discovery + protoc 25+ compatibility (system-protoc backend)

Patch release. No new features; no behavior change for the protoxy
backend (which already bundles the well-known-type protos
in-process and does not invoke the protoc binary).

**Fix #1 — WKT include-path auto-discovery.** `_compile_with_protoc`
now auto-discovers WKT include directories (the directory adjacent
to the resolved `protoc` binary, plus `/usr/include` and
`/usr/local/include` as fallbacks) and threads them into the
protoc `-I` argv AFTER caller-supplied include paths and
proto-file parents. Users importing `google/protobuf/*.proto` on
systems with split-package protoc installs — most notably
Debian/Ubuntu's `apt install protobuf-compiler`, which places
protoc at `/usr/bin/protoc` and the WKT files at
`/usr/include/google/protobuf/` without adding `/usr/include` to
protoc's search path — no longer need to pass `-I /usr/include`
themselves.

**Fix #2 — protoc 25+ end-of-options compatibility.** Drop the
`--` end-of-options separator from the protoc argv.
`_compile_with_protoc` previously appended `--` as a hardening
measure for input paths beginning with `--`, but protoc 25+
rejects that separator with `Unknown flag: --`. The separator was
accepted by earlier protoc versions; the blast radius of dropping
it is tiny (a proto path starting with `--` would now be
misinterpreted as a flag — rare-to-nonexistent in practice).

**Test update — cross-backend semantic equivalence (not byte
equivalence).** The cross-backend test that pinned
``source_code_info`` byte-equivalence between the protoxy and
protoc backends now compares **semantic** equivalence of the
``(descriptor-path → leading_comments, trailing_comments,
leading_detached_comments)`` mapping that ``leading_comment()``
actually consumes. The byte-equivalence assertion was a strong
proxy that only held when both backends used the same protoc
version; different protoc versions encode location spans
differently even though the path→comments mapping (the
production-code-visible contract) is identical. No source-code
change in production — only the test invariant was tightened to
match the real contract.

**Fix #3 — protobuf upper bound at ``<6``.** Pin
``protobuf<6`` in pyproject's ``dependencies``. protobuf 6+
removed ``FieldDescriptor.label`` and related attributes that
protokit's lint rule packs and the compatibility checker rely
on; users without the ``[compiler]`` extra (which transitively
pins protoxy → ``protobuf<6``) were silently getting protobuf 7
and an immediately-broken install. Both code paths are now
guaranteed to resolve to a tested combination. Adopting the new
descriptor API is planned for a future release.

**Fix #4 — perf-smoke fixture directory layout.** The perf-smoke
synthetic fixture wrote 50 files with distinct
``perfsmoke.file<N>`` packages into a single directory, which
post-D6c lint rules (``package/directory-same-package``, added
in 0.4.0) correctly flagged as 50 findings — a pre-existing test
bug masked locally because the smoke runs only on linux+py3.12,
which had never executed before the first public CI run.
Restructure each file into its own
``perfsmoke/file<N>/file_<N>.proto`` subtree so package and
directory align.

CI still installs protoc via apt's `protobuf-compiler` package
(protoc 3.21.x on ubuntu-latest). The 0.7.1 runtime
auto-discovery (Fix #1) makes apt's split-package WKT layout work
correctly without callers needing to pass `-I /usr/include`
explicitly. A pinned protoc 25.3 binary release was tried during
the 0.7.1 development cycle but introduced descriptor-encoding
differences from the older protoc embedded in protoxy 0.7.2 that
caused subtle lint-rule behavior drift; apt's protoc keeps the
two backends in lockstep.

Tag: `v0.7.1`. PyPI: `pip install protokit==0.7.1`.

### D6f — R6 promotion to ERROR + R9b per-rule disable (0.7.0)

D6f is a **D6e KD-1 demonstration delivery**: the first
post-closing-arc release that exercises the inverted UX
philosophy (`protokit-UX overrides buf-parity`) on a
user-facing severity decision. Two paired changes ship together:
**R9b** — full per-rule disable surface (`"off"` severity
sentinel, `disabled_rules` / `enabled_rules` pyproject lists,
`--disable-rule` / `--enable-rule` CLI flags, multi-kind
`custom/<suffix>` prefix expansion) — and **R6 promotion** —
all 5 rules in `options/deprecated_replacement` flip
WARNING → ERROR in the `default` profile only. R9b shipped
first (U2 before U1) as the safety net so the migration recipe
is real on day one, per the post-ship-adoption-monitoring
discipline.

#### Added — R9b per-rule disable (full surface)

- **`[severities]` `"<rule_id>" = "off"`** — new accepted
  value alongside `"error"` / `"warning"` / `"info"`. Intercepted
  at the config-coercion layer (`_coerce_severities`) BEFORE
  `LintSeverity` construction; the `LintSeverity` enum stays
  closed at 3 members (ERROR, WARNING, INFO). `OFF` rule_ids
  flow through the unified `ResolvedLintConfig.disabled_rules`
  set and the rule is excluded from `_loaded_specs` at engine
  setup — wire-safety invariant: `LintSeverity.OFF` never
  enters `LintFinding`. Resolves the documented 2-step `"= "info"
  + --min-severity warning"` workaround from D6e.
- **`[tool.protokit.lint] disabled_rules` / `enabled_rules`**
  pyproject lists — explicit per-rule disable + enable
  directives. Entries validated against `_R9B_RULE_ID_REGEX`
  (canonical `pack/rule-suffix`, bare `custom/<suffix>`, or
  mangled `custom/<suffix>__<kind>` forms); normalized via
  `.strip().lower()` per the input-boundary normalization
  discipline. Heterogeneous arrays, non-string elements, and
  unrecognized formats all exit 2 via
  `error[lint-pyproject-config-invalid]`.
- **`--disable-rule` / `--enable-rule` CLI flags**
  (repeatable; env-var override via `PROTOKIT_DISABLE_RULE` /
  `PROTOKIT_ENABLE_RULE`). Bad flag values exit 2 via the new
  `error[lint-cli-option-invalid]` code (distinct from
  `lint-pyproject-config-invalid` so CI scripts can attribute
  CLI-flag failures separately from pyproject-coercion
  failures). Click `multiple=True` natural empty-tuple
  sentinel — no `ParameterSource` machinery; absent flag
  yields `()` which becomes `None` in `cli_overrides`.
- **Multi-kind `custom/<suffix>` prefix expansion** at the
  config-resolution layer — `disabled_rules = ["custom/audit-
  required"]` suppresses every kind of `audit-required` (the
  bare suffix expands to all mangled forms emitted by
  `synthetic_rule_ids()`; e.g., `custom/audit-required`,
  `custom/audit-required__method`, `custom/audit-required__enum_value`).
  Per-kind disable still works via the explicit mangled form
  (`disabled_rules = ["custom/audit-required__method"]`); no
  expansion, exact match. Suffix-equality matching (NOT
  substring) so `"custom/foo"` never matches `"custom/foobar"`.
- **R8 precedence — polarity-first / tier-second** —
  ONE principle, two-step application: (1) any disable at any
  tier wins over any enable; (2) within the same polarity, CLI
  > pyproject. Resolved exhaustively in
  `ResolvedLintConfig.from_dict`; engine hot path sees only the
  effective rule set.
- **NEW `LintRuntimeWarning(category="contradictory_disable_config")`**
  — fires when a disable mechanism silently overrides a
  lower-tier enable directive (5 enumerated cases in the R8
  resolution table). Message text names the rule_id + both
  involved mechanisms so users know exactly which directive
  was overridden.
- **NEW `LintRuntimeWarning(category="unknown_rule_id")`**
  — lenient-with-warning for `disabled_rules` / `enabled_rules`
  entries that don't match any loaded rule_id. Fires at the
  engine's `unloaded_rule_ids` diff step (mirrors the
  pre-existing `severities_unloaded_rule_ids` pattern). Carries
  the normalized rule_id so users see exactly the form that
  failed to match (helps diagnose typos and case-sensitivity
  issues).
- **`_LINT_JSON_SCHEMA_VERSION` bump `"0.5"` → `"0.6"`** —
  triggered ON the two closed-Literal additions to
  `LintRuntimeWarning.category` (items 8 + 9 of the Literal),
  NOT at the delivery boundary. Per the schema-bump policy,
  one bump covers both new categories; the bump lands atomic
  with the model.py Literal additions in U2 rather than
  deferred to U3's package version bump. Consumers parsing
  the schema against `"0.5"` MUST update.
- **SARIF rule catalog `defaultConfiguration.level`** — every
  entry in `tool.driver.rules[]` now emits SARIF 2.1.0 §3.49.3
  `defaultConfiguration.level` derived from the rule's spec
  severity. IDE integrations (VS Code SARIF viewer, GitHub
  Advanced Security, etc.) can now display rule severities in
  the pre-flight rule panel without running a lint. Multi-kind
  rules emit the strictest severity across kinds.
- **SARIF runtime-warning propertyBag rule_id field** — the
  two new D6f categories
  (`contradictory_disable_config`, `unknown_rule_id`) emit a
  `rule_id` key in their SARIF `properties` bag so SARIF
  consumers can correlate warnings to rule_ids without parsing
  message text. Pre-existing rule-scoped categories keep their
  existing shape (no `rule_id` in propertyBag).

#### Changed — R6 promotion (WARNING → ERROR in default profile)

- **All 5 rules in `options/deprecated_replacement` flipped
  WARNING → ERROR** in the `default` profile. The 5 rule_ids:
  - `options/deprecated-field-must-have-replacement-comment`
  - `options/deprecated-enum-value-must-have-replacement-comment`
  - `options/deprecated-method-must-have-replacement-comment`
  - `options/deprecated-message-must-have-replacement-comment`
  - `options/deprecated-enum-must-have-replacement-comment`

  Deprecated elements MUST now carry a replacement reference
  in their leading comment OR be explicitly suppressed via one
  of the R9b mechanisms above. The leading-comment-regex
  heuristic is UNCHANGED — only the severity flips. The
  `recommended` profile is unaffected (R6 has no buf BASIC
  analogue and continues to ship `default`-only).

- **Phase 0 empirical validation** (KD-8 hard gate, captured
  in the U1 commit body): 200 random `.proto` files from
  googleapis (`random.seed(42)`) returned 19 R6 findings;
  manual classification per the KD-8 rubric returned 0 noisy
  hits (0.0%). Gate threshold was >10% OR >5 absolute noisy
  hits → STOP. Result: gate passed with substantial margin.
  Sampled hits inspected: every flag corresponds to a
  deprecated element with no replacement reference in the
  leading comment — the heuristic correctly identifies absence
  of replacement guidance, not noisy informal phrasings.

#### Behavior changes (defaults; demotable)

**R6 promotion — exit-code impact by `--max-warnings` posture:**

| Posture | Pre-0.7.0 | Post-0.7.0 |
|---|---|---|
| `--max-warnings` unset | R6 finding: exit 0 (WARNING; not counted) | R6 finding: exit 1 (ERROR; `has_error` short-circuits) — **SILENT CI-PASS REGRESSION RISK** |
| `--max-warnings 0` | R6 finding: exit 1 (counted as warning) | R6 finding: exit 1 (ERROR; `has_error` short-circuits before `max_warnings` gate) |
| `--min-severity error` | R6 finding: exit 0 (WARNING filtered by floor) | R6 finding: exit 1 (ERROR passes floor) |

This is the inverse-direction sibling of the D6e R4b
`file/syntax-specified` demotion. The posture-1 regression
("silent CI-pass") is the dominant concern: projects that
previously ignored R6 WARNINGs will see their CI flip from
green to red on upgrade.

#### Pre-upgrade migration recipe

Four paths, in increasing specificity. Pick the one matching
your project's posture:

1. **Fix the schema** (recommended). Add a replacement
   reference to the leading comment of every deprecated
   element. The heuristic matches phrasings like `Use FooBar
   instead.`, `Replaced by FooBar.`, etc. — see
   `src/protokit/schema/lint/rules/options/deprecated_replacement.py`
   for the regex.

2. **Demote one rule back to WARNING** via `[severities]`:
   ```toml
   [tool.protokit.lint.severities]
   "options/deprecated-field-must-have-replacement-comment" = "warning"
   ```

3. **Disable one rule via `"off"`** (new in D6f):
   ```toml
   [tool.protokit.lint.severities]
   "options/deprecated-field-must-have-replacement-comment" = "off"
   ```
   Equivalent to `disabled_rules = [...]` with the same rule_id.

4. **Disable the whole R6 family via `disabled_rules`** (new
   in D6f):
   ```toml
   [tool.protokit.lint]
   disabled_rules = [
     "options/deprecated-field-must-have-replacement-comment",
     "options/deprecated-enum-value-must-have-replacement-comment",
     "options/deprecated-method-must-have-replacement-comment",
     "options/deprecated-message-must-have-replacement-comment",
     "options/deprecated-enum-must-have-replacement-comment",
   ]
   ```
   The 5-rule family-list form is load-bearing for users who
   want to suppress R6 wholesale without writing 5 separate
   `[severities]` entries.

5. **Pin to 0.6.0 indefinitely**: `pip install protokit==0.6.0`.

**Cross-tier escape hatch caveat**: `--enable-rule R` does NOT
override pyproject `disabled_rules ⊇ R` (R8 polarity-first;
disable wins across tiers). The `--no-config` flag bypasses
the entire pyproject table — including profile, exclude, and
severities — so users who want to override ONE disabled rule
without losing the rest of their pyproject config MUST edit
the pyproject directly. The `contradictory_disable_config`
runtime warning fires on this case with an actionable message.

#### Flat-config-only convention

D6f explicitly does NOT implement multi-tier pyproject
inheritance (parent `disabled_rules` + child `enabled_rules`
merge semantics). protokit-lint is currently flat-config-only:
the first `pyproject.toml` encountered during the walk-up is
the sole source. The R8 polarity-first / tier-second
resolution applies WITHIN a single pyproject's lists AND
across the CLI-vs-pyproject tier boundary; layered pyproject
inheritance is explicit D6g+ scope.

#### Test coverage

- **R8 13-case precedence parametrization** at
  `tests/schema/lint/test_r9b_precedence.py` — 12 cases from
  the brainstorm R8 resolution table + 1 added post-review
  (`--enable-rule R + [severities] R = "off"`). Each case
  pins the effective load-set + the expected
  `contradictory_disable_config` emission.
- **R8b + R8c runtime warning coverage** at
  `tests/schema/lint/test_r9b_warnings.py` — every
  contradictory-config branch + every unknown-rule_id path
  emits exactly one structured warning with the rule_id +
  mechanism attribution.
- **`_coerce_disabled_rules` / `_coerce_enabled_rules`**
  consolidated parametrized coverage at
  `tests/schema/lint/_config/test_coerce_disable_enable_rules.py`
  (single test file per scope-guardian discipline — saves the
  near-duplicate two-helper split).
- **`_CoercedSeverities` namedtuple return shape** at
  `tests/schema/lint/_config/test_severities.py` — verifies
  `"off"` interception + the two-part return shape +
  rule_id normalization.
- **`cli_overrides` dispatch + intra-`from_dict` ordering** at
  `tests/schema/lint/_config/test_from_dict_r9b.py` — verifies
  the KD-2 ordering (custom_annotation_rules FIRST, then
  disable/enable coercion + prefix expansion, then R8
  precedence, then R8b warnings, then unified-disabled merge).
- **CLI Click integration** at
  `tests/schema/lint/cli/test_cli_disable_enable_rule_flags.py`
  — `multiple=True` repeatability, env-var integration, and
  the `lint-cli-option-invalid` error code path.
- **End-to-end profile-augmentation guard** at
  `tests/schema/lint/cli/test_cli_r9b_profile_augmentation.py`
  — the load-bearing regression test: setting
  `[severities] "<rule>" = "off"` produces ZERO findings on a
  rule-violating fixture via full CLI invocation. Catches the
  silent-no-op risk where `from_dict` bookkeeping never
  reaches engine setup.
- **R6 per-rule severity pin** at
  `tests/schema/lint/rules/options/test_deprecated_replacement_severity.py`
  — parametrized over all 5 R6 rule_ids on TWO surfaces (rule
  spec metadata AND engine-loaded `LintRuleSpec`); pins the
  family count (exactly 5 rules) and `default`-profile-only
  scope. Mirrors the D6e R4b regression-pin pattern.
- **R6 exit-code regression** at
  `tests/schema/lint/cli/test_cli_ci_gating.py::TestR6PromotionExitCodeRegression`
  — 3 postures (`--max-warnings` unset, `--max-warnings 0`,
  `--min-severity error`) all → exit 1 post-promotion; 2
  migration-path integration tests (R9b `--disable-rule`
  restores exit 0; `[severities]` demote restores exit 0);
  multi-ElementKind 2-rule fire pin.
- **R6 migration recipe end-to-end** at
  `tests/schema/lint/cli/test_cli_r6_migration_recipe.py` —
  all 4 migration paths verified via `--proto` + `--config`
  invocations against `cli_fixtures/d6f_r6_migration/` (5
  fixtures including the multi-ElementKind `sad_multi_element.proto`).
- **R9b CLI dedup regression** at
  `tests/schema/lint/test_cli_rule_pack_dedup.py::TestR9bCliInteractionRegression`
  (NEW class — separate from `TestRulePackDedupAcrossBuiltinPacks`
  so a failing R14b test signals R9b-specific issue, not
  `--rule-pack` dedup). 5 cases: `--disable-rule` filters
  BUILTIN_PACKS; `--enable-rule` adds without duplication;
  cross-pack-and-disable-rule interaction; idempotent
  repeated `--disable-rule`; multi-kind custom prefix expansion.
- **Migration-recipe TOML byte-equivalence fixtures** at
  `tests/schema/lint/cli/cli_fixtures/d6f_migration_recipe/`
  — 4 single-entry + 1 family-list TOML snippets that parse
  cleanly through `_coerce_severities` /
  `_coerce_disabled_rules` per the snippet-fixture
  byte-equivalence discipline. Every TOML snippet in the
  migration recipe above maps to a fixture.

#### Deferred to D6g+

- **R6 promotion in `recommended` profile** — no buf BASIC
  analogue, so promotion would diverge from buf parity without
  KD-1 justification. Stays at `default`-only.
- **Per-finding suppress mechanism**
  (`[severities] "custom/X.params.option" = "off"`) — R9b is
  rule-level only; param-level suppression is finer-grained
  scope.
- **Layered multi-pyproject inheritance** — flat-config-only
  is the current architectural reality per KD-3. Layered
  resolution is its own design problem (precedence semantics,
  attribution, override directionality) and is explicit D6g+
  scope.
- **Buf-parity aliases** (`--except-rule` / `--also-rule`) —
  12-week trigger window expires 2026-08-15. Ship if real
  user demand surfaces in that window.
- **`options/field-behavior-consistent` IDENTIFIER-based
  contradictions** — current rule covers VALUE-based
  contradictions only; IDENTIFIER-based scope is a
  rule-expansion task.
- **SHA-pinning test for D6e U3 buf snapshots** — carried
  forward from D6e U4 deferred list; orthogonal to D6f scope.

### D6e — buf BASIC closure + UX philosophy revision (0.6.0)

D6e closes the buf-parity arc: `protokit lint` now matches
**26 of 26 buf v1.69.0 BASIC rules**. Three ship surfaces land
together: a UX philosophy revision (KD-1 inverted: protokit-UX
overrides buf-parity when they conflict), the deferred
`field/not-required` rule in a new opt-in `proto2-strict`
profile, and the 26th buf BASIC rule `package/no-import-cycle`
via a Tarjan SCC pre-walk accumulator. Two Phase 0 falsifications
shaped the delivery (EV-2 for `field/not-required`, two-tier
behavior for `package/no-import-cycle` — both captured as
ce:compound learnings under `docs/solutions/best-practices/`).

#### Added — UX philosophy + `proto2-strict` profile (U1+U2)

- **D6e KD-1: hard-inverted UX philosophy** — protokit-UX
  overrides buf-parity when they conflict; proto2-specific strict
  rules ship in opt-in `proto2-strict` per KD-2 (pragmatic-not-
  dogmatic about proto2). Pinned via presence ratchet in
  `BUILTIN_PACKS` docstring + `tests/test_uxd_philosophy_principle_-
  presence_ratchet.py` so future stale-text edits cannot silently
  revert the stance.
- **D6e POSITIONING_STATEMENT** — `protokit targets buf BASIC
  coverage; defaults reflect Python-protobuf-developer ergonomics,
  not buf's defaults (see proto2-strict for opt-in proto2
  strictness).` Pinned in `BUILTIN_PACKS` docstring + README
  Schema Linting section header. Resolves the KD-1-vs-26/26
  tension by naming the bet explicitly: parity at COVERAGE,
  ergonomics at DEFAULTS.
- **`proto2-strict` opt-in profile** (NEW; D6e KD-3 + KD-11) —
  carries `field/not-required` initially. Activate via
  `--profile proto2-strict` or pyproject
  `profile = ["default", "proto2-strict"]`. Distinct from the
  deferred `strict` profile (style-strictness rules); do NOT
  consolidate per KD-3.
- **`field/not-required` rule** (`buf:FIELD_NOT_REQUIRED` parity;
  proto2-only) shipping in the new `field` rule pack — the
  deferred D6d-U3 rule. ERROR severity in `proto2-strict` profile
  only; ZERO findings in `recommended` + `default` (D6e KD-5).
  Group-typed required fields fire on the implicit lowercased
  field name per buf v1.69.0 (Phase 0 EV-3 binding).
- **NEW `field` rule pack** at `protokit.schema.lint.rules.field`
  — namespace anchor for future field-level proto2-strict rules
  per KD-11 (`field/no-group-syntax`, `field/no-explicit-default`,
  `field/packed-repeated-primitive`; none ship in D6e).
- **Parametrized CLI dedup test consolidation** at
  `tests/schema/lint/test_cli_rule_pack_dedup.py` — replaces the
  two per-flip files (`*_post_d6c.py`, `*_post_d6d.py`) with one
  parametrized test iterating over every `BUILTIN_PACKS` member.
  Promoted at the third near-copy-paste instance. ~60 LOC vs ~360
  LOC across the two prior files.

#### Added — `package/no-import-cycle` (U3, the 26th buf BASIC rule)

- **`package/no-import-cycle` rule** (`buf:PACKAGE_NO_IMPORT_CYCLE`
  parity). ERROR severity in `recommended` + `default` profiles.
  Per Phase 0 binding: file-level cyclic imports are caught at
  the COMPILE phase by both buf and protoxy; this rule fires on
  the rarer case where individual file imports are acyclic but
  the package-level import graph cycles. Emits one finding per
  cycle-closing `import` statement at the import line/column for
  byte-equivalent buf v1.69.0 parity. See `docs/solutions/best-
  practices/tarjan-scc-iterative-dfs-package-cycle-detection-
  2026-05-22.md` for the institutional knowledge captured at U3
  ce:compound.
- **`LintEngine._build_import_graph_accumulator`** pre-walk
  method (`engine.py` Step 3.5c). Iterates `compile_result.
  root_files`, builds a package-level import graph (collapsing
  multi-file P→Q edges to one), runs hand-implemented iterative
  Tarjan SCC, and emits a per-file map of cycle-closing
  `CycleEdge` entries. Reads `compile_result.source_info_-
  descriptors` for per-import line/column. Returns `None` for
  empty `root_files`, empty `MappingProxyType({})` for healthy
  codebases with no cycles.
- **`CycleEdge` dataclass** in `model.py` carrying
  `(imported_file, target_package, cycle_path, line, column)`.
- **`FileLintContext.import_cycles`** field —
  `Mapping[str, tuple[CycleEdge, ...]] | None`; populated by the
  Step 3.5c pre-walk.
- **`FileLocation` extended with optional `line: int | None` +
  `column: int | None`** (PD-12b). Open-extension change; JSON
  formatter renders `location_line` / `location_column`, SARIF
  formatter populates `physicalLocation.region.startLine` /
  `startColumn`. NO `_LINT_JSON_SCHEMA_VERSION` bump per
  [[closed-literal-discriminator-bump-trigger-2026-05-17]]
  (open extension, not a closed-Literal addition).
- **`_LintContextEmitMixin.emit()` extended with optional
  `location` kwarg** so U3's rule can emit per-import-edge with
  explicit `FileLocation(file, line, column)` rather than the
  default whole-file context location.
- **Iterative Tarjan SCC + iterative forward cycle walk**
  (~80 LOC at engine.py module level). Iterative posture
  (explicit work stack, not recursion) guards against
  `RecursionError` on SCCs ≥ ~999 packages. ce:review confirmed
  the discipline must apply to ALL DFS helpers on the same
  graph, not just Tarjan.

#### Changed — behavior delta

- **`file/syntax-specified` demoted ERROR → WARNING** in
  `recommended` + `default` profiles (D6e R4b per KD-2
  pragmatic-not-dogmatic). The rule still surfaces the signal
  but does NOT fail CI on proto2 files by default.
- **Buf-parity headline** `"25 of 26 BASIC rules"` →
  `"26 of 26 buf v1.69.0 BASIC rules"` per KD-9. Closing-arc
  complete; the v1.69.0 qualifier is load-bearing for future
  drift detection if buf ships a new BASIC rule in a later
  version.

#### Behavior changes (defaults; demotable)

**`file/syntax-specified` WARNING demotion — exit-code impact by
`--max-warnings` posture:**

| Posture | Pre-0.6.0 | Post-0.6.0 |
|---|---|---|
| `--max-warnings` unset | proto2 file: exit 1 (ERROR) | proto2 file: exit 0 (WARNING; not counted) — **silent CI-pass regression risk** |
| `--max-warnings 0` | proto2 file: exit 1 | proto2 file: exit 1 (counted as warning instead of error) |
| `--min-severity error` | proto2 file: exit 1 (ERROR passes severity floor) | proto2 file: exit 0 (WARNING filtered by severity floor) |

`package/no-import-cycle` at ERROR in `recommended` + `default`
fires on package-level cycles where individual file imports are
acyclic. Codebases with such cycles (rare in healthy projects;
file-level cycles are caught at COMPILE phase) flip CI from
green to red on upgrade. Demote per the migration recipe.

#### Pre-upgrade migration recipe

- **Want explicit ERROR enforcement of `file/syntax-specified`?**
  ```toml
  [tool.protokit.lint.severities]
  "file/syntax-specified" = "error"
  ```
- **Want proto2-strict checks?**
  ```toml
  [tool.protokit.lint]
  profile = ["default", "proto2-strict"]
  ```
- **Want to demote `field/not-required` after opting in?**
  ```toml
  [tool.protokit.lint.severities]
  "field/not-required" = "warning"
  ```
- **Have package-level import cycles you're not ready to fix?**
  ```toml
  [tool.protokit.lint.severities]
  "package/no-import-cycle" = "warning"
  ```
  Or demote to INFO for filtering out of `--min-severity warning`:
  ```toml
  [tool.protokit.lint.severities]
  "package/no-import-cycle" = "info"
  ```
  **Note**: file-level cyclic imports are caught at the protobuf
  COMPILE phase by both buf and protokit's compiler and are NOT
  affected by this rule.
- **Pin to 0.5.0 indefinitely?** `pip install protokit==0.5.0`

#### Phase 0 falsifications (audit-trail)

Two Phase 0 empirical verifications during D6e revealed
brainstorm-inherited claims that didn't survive contact with
real buf v1.69.0 behavior:

**EV-2 falsification (U2, 2026-05-22)**: the brainstorm framed
a "documented extend-block divergence" where buf would fire
`FIELD_NOT_REQUIRED` on extend-block `required` fields while
protokit (whose engine walker does not iterate
`fd.extensions_by_name` or `Message.extensions_by_name`) would
not. Both buf v1.69.0 AND protokit's compiler reject `required`
extension fields at parse layer (`invalid cardinality: 2`); the
construct cannot be compiled so no rule-level divergence exists.
`field/not-required` ships with clean buf-parity — no asterisk,
no four-site documentation, no `_PARITY_EXCEPTIONS` entry, no
walker-extension backlog. Captured at
`docs/solutions/best-practices/phase-0-empirical-verification-
falsifies-brainstorm-assumption-2026-05-22.md`.

**Two-tier behavior discovery (U3, 2026-05-22)**: the brainstorm
framed `package/no-import-cycle` as generic cross-file cycle
detection. Phase 0 revealed file-level cycles are caught at
COMPILE phase by both buf and protoxy; the rule's actual
operational ground is package-level cycles where individual
file imports are acyclic. Also: emission shape is per-import-
edge (not per-root-file fan-out as PD-6 originally bound). Plan
PD-6/PD-7/PD-8 revised before implementation. Captured at
`docs/solutions/best-practices/phase-0-narrowing-rule-reachable-
but-narrower-than-brainstorm-assumed-2026-05-22.md` (sibling to
EV-2 falsification with a different failure mode).

#### Test coverage

- **U2 parity gate** at `tests/parity/test_parity_field.py` —
  4 fixtures (good, proto2_required, proto2_optional,
  proto3_field) PASS byte-equivalent vs buf v1.69.0.
- **U3 parity gate** at `tests/parity/test_parity_package_no_-
  import_cycle.py` — 5 multi-file fixtures + 3 collection-time
  invariants. All PASS against committed buf v1.69.0 NDJSON
  snapshots at `tests/schema/lint/rules/fixtures/package_no_-
  import_cycle/_buf_smoke/recorded/*.json`.
- **`leaf_files_in_cyclic_pkg` fixture** explicitly verifies
  that sibling leaf files in cyclic packages do NOT emit
  findings — pins the over-emission UX concern as a regression
  guard (per Option B design + ce:review user concern).
- **Two-tier parity assertion** (ce:review U3 follow-up): the
  U3 parity test asserts both finding-set parity (Tier 1 via
  shared helper) AND per-finding line/column byte-equivalence
  (Tier 2 against buf's `start_line`/`start_column`). Without
  Tier 2, the Option B "byte-equivalent buf parity" design claim
  would have been documentation-only. Captured at
  `docs/solutions/best-practices/parity-gate-must-assert-at-
  design-claim-granularity-2026-05-22.md`.
- **R4b CLI exit-code regression test** at
  `tests/schema/lint/cli/test_cli_ci_gating.py::TestMaxWarnings-
  ExitLadder::test_proto2_file_under_default_profile_exits_0_-
  post_r4b_demotion` — pins the post-R4b exit-0 behavior on
  proto2 files end-to-end via CliRunner.
- **EV-1 (editions) + EV-4 (multi-file proto2+proto3 mix)
  coverage** at `tests/schema/lint/rules/test_field.py`.

#### Deferred to D6f+

- **R6 (`options/deprecated-replacement`) severity promotion to
  ERROR.**
- **R9b `"off"` severity value support** (existing `[severities]`
  overrides at `"error"`/`"warning"`/`"info"` continue to work).
- **`LintRuleSpec.parity_note` structured field** at specimen #3
  trigger per PD-10. With EV-2 falsification dropping the
  field/not-required divergence, `file/syntax-specified`
  remains the sole specimen #1; sentinel re-arms at #3.
- **Any R4 audit-pass findings from U1's audit of D6a-D6c rules**
  (with N=3/M=8-weeks PD-11 forcing-function defaults; per-item
  N/M may tighten for high-blast-radius findings).

### D6d — option-aware pack expansion + AIP-203 well-formedness (0.5.0)

D6d ships the strategic-differentiator headline as the
**0.5.0 release**: option-aware pack expansion via user-declarable
custom-annotation rules, plus the first AIP-203 well-formedness
validator for `(google.api.field_behavior)` annotation lists. Two
new rules + one new synthetic-rule infrastructure land:

1. **`custom/<user-suffix>`** — synthetic per-requirement rule_ids
   materialized from pyproject `[[tool.protokit.lint.custom_annotation_rules]]`
   array-of-tables entries. Presence + closed-value-set semantics
   over scalar option values, including enum-identifier
   normalization. Users now declare option-aware lint requirements
   in `pyproject.toml` without writing Python.
2. **`options/field-behavior-consistent`** — well-formedness
   validator for `(google.api.field_behavior)` annotation lists
   (duplicate values, `FIELD_BEHAVIOR_UNSPECIFIED` rejection per
   AIP-203, contradictory-pair detection). Three dict-shaped
   `violation_kind` arms. Ships in the `default` profile only;
   `recommended` users see zero new findings.

The buf BASIC parity numerator is unchanged at **25 of 26 +
1 scheduled**. The +1 scheduled rule is `FIELD_NOT_REQUIRED` (a
proto2-only BASIC rule); it was originally scoped for D6d but
deferred to D6e+ per the 2026-05-20 strategic-deferral note in
`docs/plans/2026-05-19-001-feat-d6d-option-aware-pack-expansion-plan.md`.
The 26th BASIC rule (`PACKAGE_NO_IMPORT_CYCLE`) also remains
deferred — its cross-file cycle-detection algorithm is not
amenable to the D6c Arch-D pre-walk accumulator pattern.

Teams using `recommended` will see no new findings. Teams using
`default` AND consuming `(google.api.field_behavior)` in their
schemas may see new warning-severity findings; the pre-upgrade
migration recipe below covers the demotion paths.

#### Added

- **`custom/<user-suffix>` synthetic-rule infrastructure** — new
  pyproject array-of-tables `[[tool.protokit.lint.custom_annotation_rules]]`
  declares option-aware annotation requirements without writing
  Python. Each entry materializes a synthetic rule_id of the form
  `custom/<rule_suffix>` participating in profile composition +
  `[severities]` overlay exactly like a built-in rule. The per-entry
  field schema (`rule_suffix`, `option`, `element_kinds`,
  `allowed_values`, `severity`) is documented in full in the README
  Schema Linting section under "Custom annotation rules" (the
  canonical source); the worked-example fixture at
  `tests/schema/lint/cli/cli_fixtures/d6d_custom_annotation/pyproject.toml`
  is the executable reference.

  Footgun to flag: `option` is the bare descriptor-pool name
  (`example.audit_level`), NOT the parenthesized proto-source form
  (`(example.audit_level)`). `pool.FindExtensionByName` accepts only
  the bare form; passing parens silently emits one
  `LintRuntimeWarning(category="custom_annotation_extension_unresolved")`
  per file instead of firing.

  Unresolved-extension behavior: when `pool.FindExtensionByName`
  raises `KeyError` (the configured extension is not in any proto
  file's compile set), the rule emits one structured
  `LintRuntimeWarning(category="custom_annotation_extension_unresolved")`
  per `(rule_id, file)` pair naming the synthetic rule_id and skips
  firing. KD-8 invariant: `BUILTIN_PACKS` MUST NEVER ship a
  `custom/*` rule_id — the `custom/` prefix is reserved for user
  declarations.

- **`options/field-behavior-consistent`** — warning-severity rule
  in the `default` profile only. AIP-203 well-formedness validator
  with three dict-shaped `violation_kind` arms:

  * `options/field-behavior-consistent/duplicate-value` — same
    `FieldBehavior` enum identifier appears 2+ times in the
    annotation list. One finding per duplicated value (NOT per
    duplicate occurrence), emitted in alphabetic-by-value order.
  * `options/field-behavior-consistent/unspecified-value` —
    `FIELD_BEHAVIOR_UNSPECIFIED` appears in the list. AIP-203
    forbids the zero value as an explicit annotation.
  * `options/field-behavior-consistent/contradictory-pair` — two
    values appear that are mutually exclusive under AIP-203
    semantics. Curated set (5 pairs): `(OPTIONAL, REQUIRED)`,
    `(REQUIRED, OUTPUT_ONLY)`, `(INPUT_ONLY, OUTPUT_ONLY)`,
    `(IMMUTABLE, OUTPUT_ONLY)`, `(IMMUTABLE, INPUT_ONLY)`.
    `IDENTIFIER`-based contradictions are deliberately excluded —
    AIP-203 contextual semantics make a hard contradiction claim
    harder to defend.

  Unresolved-extension behavior: when the user's compile set does
  NOT include `google/api/field_behavior.proto` (i.e.,
  `pool.FindExtensionByName("google.api.field_behavior")` raises),
  the rule emits one deduplicated
  `LintRuntimeWarning(category="extension_unresolved")` per file and
  skips firing.

- **Dynamic-pool extension-access helper** — new internal module
  `protokit.schema.lint._extension_access` (helpers:
  `get_pool_bound_options_class`,
  `resolve_enum_value_for_comparison`) factors out the bootstrap-
  pool re-parse workaround that lets option-aware rules read
  extension values registered through `protoxy`-built
  `DescriptorPool`. The naive `protokit.options.get_option_value`
  path raises `KeyError("Extension doesn't match")` on dynamic-pool
  extension descriptors; the helper builds a pool-bound options
  class via `message_factory.GetMessageClass` and re-parses the
  serialized options bytes. Classified INTERNAL — consumers should
  not depend on the module path or signatures.

- **Worked example** — `tests/schema/lint/cli/test_d6d_custom_annotation_example.py`
  exercises the full `custom/<suffix>` lifecycle end-to-end:
  pyproject config → synthetic rule materialization → finding
  emission → JSON output, plus presence-only and closed-value-set
  variants and severity-overlay verification.

#### Changed

- **`_LINT_JSON_SCHEMA_VERSION`** advances `"0.3"` → `"0.5"` in two
  closed-Literal-discriminator steps per the bump contract at
  `_builtin_lint.py:227-312`:

  * **U1**: `"0.3"` → `"0.4"` for the sixth `LintRuntimeWarning.category`
    value `"custom_annotation_extension_unresolved"` (synthetic
    `custom/<suffix>` rule skipped because its configured
    extension is not registered in the compile pool).
  * **U2**: `"0.4"` → `"0.5"` for the seventh value
    `"extension_unresolved"` (built-in option-aware rule skipped
    because the compile set is missing the well-known proto
    its depended-on extension lives in). Distinct from the U1
    sixth value: same root condition, different root cause (user
    mis-configured pyproject vs user did not include googleapis).
    Consumers discriminate via the `category` field without text
    parsing.

  Consumers that exhaustively switch on `LintRuntimeWarning.category`
  (per the mypy-strict narrowing pattern documented on the
  dataclass) MUST extend their match construct to handle BOTH new
  cases. The two cases share a deduplication discipline (at most
  one warning per `(rule_id, file)` pair) so consumer cardinality
  is bounded.

- **`BUILTIN_PACKS`** grows from 7 packs to 8 packs with the
  addition of `options.field_behavior`. The auto-load tuple order
  is unchanged for existing packs.

#### Behavior changes (defaults; demotable)

- **`custom/<suffix>` synthetic rules** fire ONLY when the user
  declares them in `pyproject.toml`. Zero-config invocation is
  unaffected.

- **`options/field-behavior-consistent`** fires under the `default`
  profile. `--profile recommended` users see ZERO new findings on
  the 0.5.0 upgrade. `default`-profile users whose schemas consume
  `(google.api.field_behavior)` will see new warning-severity
  findings if their annotation lists contain duplicates, the
  `FIELD_BEHAVIOR_UNSPECIFIED` zero value, or any of the 5 curated
  contradictory pairs. The rule does NOT fire on absence — it is a
  well-formedness validator, not a presence enforcer.

- **Wire format** — both structured-output formats advance their
  schema-version field to `"0.5"` in parity:
  - `lint_json["schema_version"] = "0.5"`
  - `lint_sarif.runs[0].properties.lint_schema_version = "0.5"`

  Both surfaces share the same `_LINT_JSON_SCHEMA_VERSION` constant
  so the values always match. Both new `LintRuntimeWarning.category`
  values must be handled by exhaustive-switch consumers per the
  closed-Literal contract documented above.

#### Pre-upgrade migration recipe

Teams whose CI passes on protokit 0.4.0 fall into four groups:

- **`recommended` users** — no migration needed. Zero new findings
  (this rule ships in `default` only).
- **`default` users without `(google.api.field_behavior)`** —
  zero new findings, but the rule does emit one
  `LintRuntimeWarning(category="extension_unresolved")` per file
  on every invocation (deduplicated per `(rule_id, file)`).
  Visible in `--format=json runtime_warnings`, in `--statistics`
  output as `runtime-warnings: N`, and (above the `_LINT_HUMAN_SUMMARIZATION_THRESHOLD`)
  in stderr. To suppress the warning surface entirely: demote the
  rule (see path 2 below). To keep the warning while suppressing
  the `--statistics` row: `--no-statistics`.
- **`default` users with `(google.api.field_behavior)`** — review
  new findings; choose one of the demotion paths below per rule.
  Each affected field can emit up to ~14 findings (5 contradictory
  pairs + 8 duplicate-value arms + 1 unspecified-value); a
  googleapis-heavy schema with K affected fields has worst-case
  ~14·K findings on first 0.5.0 invocation.
- **`default` users with `--max-warnings N`** — warning-severity
  findings count against `--max-warnings`. Teams with a tight cap
  may need to raise the cap, demote the rule, or fix the schema
  before upgrading.

**Numbered demotion paths**, ranked by team situation:

1. **Fix the schema — preferred** (when the violation is real
   schema drift). Remove duplicate `field_behavior` entries,
   replace `FIELD_BEHAVIOR_UNSPECIFIED` with a meaningful
   value (or drop the annotation entirely), and resolve
   contradictory pairs per AIP-203 guidance.

2. **Demote the rule to `info`** (per-rule severity escape hatch).
   The rule ships at `warning`; demoting to `info` drops the
   findings below the default `min_severity = "warning"` floor at
   `LintProfile.min_severity` (see `model.py`), so they enter
   `report.filtered_count` rather than `report.findings`. The
   `--statistics` footer shows them under `filtered: N`. To
   surface the demoted findings as advisory output, pair with
   `--min-severity info`:
   ```toml
   [tool.protokit.lint.severities]
   "options/field-behavior-consistent" = "info"
   ```
   ```bash
   protokit lint --min-severity info <inputs>   # to see them
   ```
   Note: `"off"` is **NOT** currently a valid severity value
   (`LintSeverity` accepts `"error"` / `"warning"` / `"info"`
   only). The R9b per-rule disable mechanism is scheduled for
   D6e+; until then, demote to `info` instead. If the
   `[tool.protokit.lint.severities]` table already exists in your
   `pyproject.toml`, **add the key to the existing table** rather
   than re-declaring the section header (TOML rejects duplicate
   section headers).

3. **Raise `--max-warnings N`** (or remove the cap) — for teams
   whose only blocker is the warning-count gate, not the findings
   themselves.

**No `pyproject.toml`?** A 3-line stub at the repo root suffices —
protokit discovers `pyproject.toml` independently of pip/build
tooling, so the file does not need to define a build system. (See
the D6c migration recipe for the exact stub shape.)

#### Upgrade notes (triage recipe)

1. Run `protokit lint <inputs>` against your protos under the
   `default` profile.
2. If exit code 0 and `--statistics` shows no warning rows: no
   migration needed beyond optionally suppressing the
   `runtime-warnings: N` row (see groups above).
3. If `options/field-behavior-consistent` findings appear: choose
   one of the demotion paths above. Most teams will land on path
   1 (fix the schema) for AIP-203 well-formedness issues.
4. Re-run after applying demotion/fix; commit the updated
   `pyproject.toml` or schema fix.

#### Worked example (synthetic `custom/<suffix>`)

The CI-runnable fixture at
`tests/schema/lint/cli/test_d6d_custom_annotation_example.py` +
`tests/schema/lint/cli/cli_fixtures/d6d_custom_annotation/`
demonstrates the full custom-annotation lifecycle. A minimal
pyproject entry:

```toml
[[tool.protokit.lint.custom_annotation_rules]]
rule_suffix    = "audit-required"
option         = "example.audit_level"
element_kinds  = ["method"]
allowed_values = ["LOW", "HIGH", "CRITICAL"]
severity       = "error"
```

materializes a synthetic `custom/audit-required` rule that fires
on every method whose `(example.audit_level)` annotation is absent OR set to
a value outside `{LOW, HIGH, CRITICAL}`. The extension itself is
defined in user-controlled proto files (e.g.,
`extend google.protobuf.MethodOptions { optional AuditLevel
audit_level = 50000; }`); protokit reads the option value via the
dynamic-pool re-parse helper at
`protokit.schema.lint._extension_access`.

#### Consumer migration (Python API + JSON / SARIF wire format)

- **`LintRuntimeWarning.category`** Literal grows from 5 values to
  7. Consumers exhaustively switching on `category` (per the
  mypy-strict narrowing pattern documented at
  `src/protokit/schema/lint/model.py:573-581`) MUST add branches
  for `"custom_annotation_extension_unresolved"` (D6d U1) and
  `"extension_unresolved"` (D6d U2). The two values share a root
  symptom (the rule could not resolve its configured extension)
  but discriminate the root cause (user pyproject mis-configuration
  vs user compile-set incomplete).

- **`custom/<suffix>` finding shape** (synthetic-rule path):
  - `violation_kind` is one of `"custom-annotation-absent"` (the
    option is not present on the descriptor) or
    `"custom-annotation-value-mismatch"` (the option is present
    but its value is outside `allowed_values`).
  - `params` always carries `"rule_id"` (the synthetic
    `custom/<suffix>` id) and `"option"` (the configured
    fully-qualified extension name in bare form).
  - `params["actual_value"]` is present only on the value-mismatch
    arm — a string-coerced enum identifier (or raw scalar) of the
    rejected value.

- **`options/field-behavior-consistent` finding shape** (built-in
  AIP-203 rule):
  - `violation_kind` is one of `"options/field-behavior-consistent/duplicate-value"`,
    `"options/field-behavior-consistent/unspecified-value"`, or
    `"options/field-behavior-consistent/contradictory-pair"`.
  - `params` always carries `"field_name"`. The duplicate + unspecified
    arms additionally carry `"value"`; the contradictory-pair arm
    carries `"value_a"` + `"value_b"` (alphabetically sorted).

- **`protokit.schema.lint._extension_access`** is **INTERNAL** —
  not part of the public surface; consumers that need pool-bound
  extension access should use
  `protokit.options.get_option_value` for ordinary descriptor-pool
  cases and treat the dynamic-pool re-parse workaround as
  implementation detail.

- **`protokit.schema.lint._custom_rules`** is similarly
  **INTERNAL** — the synthetic-module materialization contract may
  change pre-1.0 as the option-aware path accumulates real-world
  evidence.

- **`CustomAnnotationRuleSpec`** at
  `protokit.schema.lint._config` is **INTERNAL** — the spec
  dataclass models a validated pyproject entry; consumers should
  treat declarative configuration via the pyproject table as the
  public surface.

#### Deferred to D6e+

D6d explicitly defers the following items (rolled forward from D6c
+ the 2026-05-20 strategic-deferral revision):

- **`FIELD_NOT_REQUIRED`** — the proto2-only buf BASIC rule
  originally scoped for D6d U3. Deferred per the umbrella
  brainstorm Strategic Deferral section: the rule's scope, while
  individually small, would have widened the D6d release surface
  and risked muddying the headline. The +1 scheduled rule rolls
  forward; D6e+ owns implementation.
- **`PACKAGE_NO_IMPORT_CYCLE`** — the 26th buf BASIC rule;
  cross-file cycle-detection algorithm requires DAG construction
  + cycle detection, not amenable to the D6c Arch-D accumulator
  pattern.
- **R6 deprecated-replacement promotion to `recommended`** —
  pending real-world experience with the leading-comment heuristic
  accuracy + the corpus signal from the 0.5.0 release window.
- **`strict` profile rule enumeration** — placeholder profile name
  reserved for a future curation pass.
- **R9b per-rule disable/enable CLI flag** — `[severities] = "off"`
  remains the de-facto disable mechanism.
- **`LintLocation` exhaustiveness contract decision** —
  whether the location discriminator becomes a closed Literal or
  remains an open structural variant.
- **`IDENTIFIER`-based contradictory pairs in
  `options/field-behavior-consistent`** — pending AIP-203 corpus
  evidence; the curated set holds the line at 5 pairs.
- **Long-lived engine config-reload contract for synthetic rules**
  — D6d's `_custom_rules` materialization assumes a CLI-style
  one-shot engine lifecycle (the synthetic module is built once at
  config-load); long-lived consumers (D6e+ MCP / IDE integrations)
  will need a rebuild discipline documented as part of the engine
  API.

### D6c — cross-file lint dispatch (Arch-D pre-walk accumulator) + 25/26 buf BASIC parity (0.4.0)

D6c adds the first cross-file lint dispatch infrastructure (Arch-D
pre-walk accumulator + `FileLintContext.directory_packages` field) and
the first two rules to consume it: R8 `package/same-directory` and R8b
`package/directory-same-package`. Combined with the [Corrected] entry
below, this brings `protokit lint` to **25 of 26 buf BASIC rules**.
The remaining 26th, `PACKAGE_NO_IMPORT_CYCLE`, defers to D6d (its
cross-file cycle-detection algorithm — DAG construction + cycle
detection — is not amenable to the Arch-D accumulator pattern).
`FIELD_NOT_REQUIRED` (a proto2-only buf BASIC rule, not counted in
protokit's 26-rule baseline) also defers to D6d alongside.

Teams whose protos have inconsistent package/directory layout (the
same package declared in multiple directories, or multiple packages
declared in the same directory) will see NEW error-severity findings
on upgrade; the pre-upgrade migration recipe below covers the 5
demotion paths.

#### Added

- **R8 `package/same-directory`** — ERROR-severity cross-file rule in
  both `recommended` + `default` profiles. Fires when files declaring
  the same proto `package` live in two or more distinct directories.
  Message template:
  `Multiple directories "<dir-list>" contain files with package "<pkg>".`
  Directory list is alphabetic, comma-no-space (`d1,d2,d3`); proto-root
  files canonicalize to `"."` (matching buf v1.69.0 byte-for-byte).

- **R8b `package/directory-same-package`** — ERROR-severity cross-file
  rule in both `recommended` + `default` profiles. Fires when a single
  directory contains files declaring two or more distinct packages
  (or, per buf's empirical behavior, a mix of declared-package + no-
  package files). **Three** distinct message templates discriminate
  the directory's package mix, surfaced through three `violation_kind`
  closed-set discriminator values:
  - Standard (`package/directory-same-package`) — 2+ declared packages,
    no packageless files:
    `Multiple packages "<pkg-list>" detected within directory "<dir>".`
  - Empty-mixed-single (`package/directory-same-package/empty-mixed-single`)
    — exactly 1 declared package + ≥1 packageless file:
    `Package "<declared-pkg>" and file with no package detected within directory "<dir>".`
  - Empty-mixed-multi (`package/directory-same-package/empty-mixed-multi`)
    — 2+ declared packages + ≥1 packageless file:
    `Multiple packages "<pkg-list>" and file with no package detected within directory "<dir>".`

  The third arm was added at U3 ce:work after the parity gate's first
  run surfaced a real divergence from buf v1.69.0 on the multi-declared
  + packageless case — the brainstorm-inherited claim that buf produces
  a single declared-package value in this template was empirically
  wrong. See [[empirical-parity-gate-surfaces-latent-helper-bug-at-implementation-time-2026-05-18]]
  Case 4 for the latent-helper-bug pattern.

- **Arch-D pre-walk accumulator** — `LintEngine._build_directory_package_accumulator`
  returns a dual-view `(by_package, by_directory)` tuple from one
  pass over `compile_result.root_files`. Cross-file rule families
  consume the views via `FileLintContext.directory_packages` (per-
  package inner view) and `FileLintContext.directory_packages_by_dir`
  (per-directory inverted index — O(1) lookup for R8b). Lifecycle
  mirrors R7's `_build_package_options_accumulator`: built once per
  `run()`, threaded into every `FileLintContext`, reset to `None` in
  the `finally` block.

- **10-fixture empirical buf-parity gate** at
  `tests/parity/test_parity_package_directory.py` — SHA-pinned buf
  v1.69.0 NDJSON snapshots covering all R8 + R8b boundary cases:
  matched-dir, mismatched-dir, split-package-multi-dir, single-file-dir,
  proto-root-mixed (5 base); no-package-mixed (multi-declared +
  packageless, the OQ-4 sub-question); n3-directories-split,
  n3-packages-same-dir, cofire-r8-r8b (3 edge-case discriminators);
  single-declared-no-package (ce:review Finding #3 follow-up exercising
  the empty-mixed-single arm separately from the multi case).

- **`assert_parity_multi_file` three-arm partition** at
  `tests/parity/conftest.py` — extended to dispatch on
  R7-family + R8/R8b family + remaining-rules via three frozensets
  derived from `RULE_ID_MAP` (per KTD-3 + KTD-12: no sibling-isolated
  rule_id maps; consume the SSOT directly).

#### Corrected

- **buf BASIC parity numerator: `17 of 18` → `25 of 26`.** The inherited
  "18 buf BASIC rules" claim from D6a / D6b CHANGELOG sections was
  empirically wrong — D6c Phase 0 verification against buf v1.69.0
  documentation enumerated **26 BASIC rules**. Of those, protokit
  shipped 23 by literal `buf:` source_spec attribution through D6b
  (24 effective, with `naming/snake-case-fields` semantic-equivalence
  to `FIELD_LOWER_SNAKE_CASE`). D6c addresses both the count and the
  audit trail:
  - R8 + R8b add 2 rules → 25 of 26.
  - `naming/snake-case-fields` source_spec corrected from
    `"https://google.aip.dev/122"` to `"buf:FIELD_LOWER_SNAKE_CASE"`
    so the 25-of-26 numerator is grep-visible in
    `--list-rules --format=json` output rather than depending on
    semantic-equivalence reasoning. AIP-122 attribution moved to the
    rule module docstring.

  Historical D6a + D6b CHANGELOG sections retain their original
  numerator framing as the audit trail of past deliberation — the
  correction lives here, not as a rewrite of past sections. See
  [[plan-review-verify-prior-art-citations-2026-05-15]] for the
  brainstorm-time discipline that should have caught this earlier
  in the delivery chain.

#### Fixed

- **U7 KD-7 hygiene consolidation** — `_build_package_same_rule_id_map`
  at `tests/parity/test_parity_package_same.py:84-117` deleted in
  favor of consuming `RULE_ID_MAP` from
  `tests/parity/conftest.py` directly. The R7 parametrize source
  now derives the proto-id → buf-id map by filtering `RULE_ID_MAP`
  on the `"buf:PACKAGE_SAME_"` prefix.
- **Compound-backslash+quote escape parity** — new BUF_BINARY snapshot
  at `tests/schema/lint/rules/fixtures/package_same/_buf_smoke/recorded/`
  covers the case where an option value contains both `\` and `"` in
  the same string. Validates `_escape_message_value`'s two-step
  backslash-then-quote order against buf v1.69.0 byte-for-byte.

#### Behavior changes (defaults; demotable)

- **R8 + R8b fire as `error` on both `recommended` and `default`
  profiles.** Teams whose protos have cross-directory package
  scattering OR multiple packages in a single directory will see
  NEW error-severity findings on first 0.4.0 invocation. This is
  buf BASIC parity behavior; both rules surface real cross-file
  consistency issues that buf v1.69.0 also flags.

- **Wire format unchanged** — `lint_json["schema_version"]` stays
  `"0.3"`; `lint_sarif.runs[0].properties.lint_schema_version` stays
  `"0.3"`. R8 + R8b add new `rule_id` strings but `findings` is an
  additive list and `LintRuntimeWarning.category` Literal is
  unchanged.

#### Pre-upgrade migration recipe

Teams whose CI currently passes on protokit 0.3.0 with
`--profile recommended` and whose protos have cross-directory
package scattering OR multiple packages in a single directory will
see RED CI on first 0.4.0 invocation.

**Worst-case adoption math.** A package with M files scattered
across N > 1 directories produces M R8 findings (one per file —
all-disagreers-fire matching buf v1.69.0). A directory containing
K distinct packages produces files_in_dir R8b findings (one per
file in the directory). The combined upper bound on a mixed-
layout legacy corpus is the sum of M_p findings across each
cross-directory package p, plus the sum of files_d findings
across each multi-package directory d.
Mitigations below scale per-rule.

**5 numbered demotion paths**, ranked by team situation (not by
"rightness"):

1. **Fix the layout — preferred** (when the layout drift is
   unintentional). Reorganize files so each package lives in a
   single directory (R8 path) and each directory contains files
   from a single package (R8b path). When co-fire occurs on the
   same file (KTD-9): **resolve R8b first** (split the directory
   into single-package subdirectories), then R8 typically dissolves
   as a side-effect.

2. **Demote a specific R8/R8b rule to `warning`** (per-rule severity
   escape hatch; findings stay visible but don't fail CI). Add to
   `pyproject.toml`:
   ```toml
   [tool.protokit.lint.severities]
   "package/same-directory" = "warning"
   "package/directory-same-package" = "warning"
   ```
   Multiple keys compose. Demoted rules still report findings but
   do not fail CI (under default `--min-severity error`). Demote
   to `info` for fully advisory output.

3. **Disable a specific rule** (legitimate for INTENTIONAL layout
   drift — e.g., a polyrepo monorepo where each subdirectory is
   independently owned and intentionally lives in its own package):
   ```toml
   [tool.protokit.lint.severities]
   "package/same-directory" = "off"
   ```
   Disabled rules are invisible to downstream consumers of
   `lint_json`/`lint_sarif`; prefer demotion to `warning` when you
   want findings to remain visible.

4. **Pin to the prior minor version** (deferral fallback — last
   resort):
   ```toml
   # pyproject.toml or requirements.txt
   "protokit~=0.3.0"
   ```
   Reserves time to address R8 + R8b findings on the team's
   schedule. **Cost**: pinning forgoes future 0.4.x bug fixes for
   the rule families you already use. Prefer paths 1-3 for teams
   who plan to remain on protokit beyond one quarter.

5. **Python API consumers** — for programs invoking `LintEngine`
   directly (not through the `protokit lint` CLI), apply the
   overlay via `dataclasses.replace` on the resolved profile:
   ```python
   from dataclasses import replace
   from protokit.schema.lint.model import LintProfile, LintSeverity
   from protokit.schema.lint.rules import package

   base = LintProfile.from_pack(package, "default")
   overrides = {
       "package/same-directory": LintSeverity.WARNING,
       "package/directory-same-package": LintSeverity.WARNING,
   }
   profile = replace(
       base,
       rule_severity_overrides={
           **base.rule_severity_overrides, **overrides,
       },
   )
   ```
   Notes: `LintProfile` is a frozen dataclass — mutate via
   `dataclasses.replace`, not attribute assignment.
   `rule_severity_overrides` keys are `rule_id` strings; values are
   `LintSeverity` enum members (`ERROR`/`WARNING`/`INFO`), not raw
   strings. `LintProfile.compose(*profiles)` composes multiple
   `LintProfile` instances (most-strict-wins for severity); it does
   NOT accept a profile + dict.

**No `pyproject.toml`? Create a minimal one.** Paths 2-3 require a
`pyproject.toml` for the `[tool.protokit.lint.severities]` overlay.
Teams using `requirements.txt`-only Python tooling can add a 3-line
stub at the repo root:

```toml
[tool.protokit.lint.severities]
"package/same-directory" = "warning"
```

protokit discovers `pyproject.toml` independently of pip/build
tooling — the file does not need to define a build system.

**Accepted-tradeoff scenarios to plan for:**

- **Empty-package mixed-directory.** Files without an explicit
  `package` declaration that share a directory with declared-package
  files will trigger R8b's empty-package message template. Common
  on legacy corpora that gradually added `package` declarations
  per-file rather than per-directory. Mitigations: declare
  `package` on all files in the directory (preferred), OR demote
  `package/directory-same-package` and address gradually.

- **Vendored / generated protos.** Vendored well-known-types,
  generated stubs, or imported third-party protos may have layout
  patterns out of your team's control. Mitigations: `exclude`
  vendored paths via the `exclude` key in `pyproject.toml`
  (gitignore-style globs), OR demote R8/R8b per-rule for repos
  that intentionally vendor cross-layout protos.

- **Co-fire scenarios (KTD-9).** When R8 and R8b both fire on the
  same file, treat R8b as the primary signal: a directory with
  multiple packages is the structural cause; the cross-directory
  package spread is often a secondary consequence. Fix R8b first;
  R8 frequently dissolves once each directory has a single package.

#### Upgrade notes (triage recipe)

1. Run `protokit lint --profile recommended <inputs>` against your
   protos.
2. If exit code 0: no migration needed; the bump is clean.
3. If R8 / R8b findings appear: choose one of the 5 demotion paths
   above per rule. Most teams will land on path 1 (fix the layout)
   for unintentional drift and path 3 (`"off"` overlay) for
   intentional per-subsystem divergence.
4. For co-fire situations, fix R8b first (split directories into
   single-package), then re-run — R8 commonly dissolves.
5. Re-run after applying demotion/fix; commit the updated
   `pyproject.toml` or proto layout fix.

#### Consumer migration (Python API)

- **`FileLintContext.directory_packages`** (new at D6c U1) and
  **`FileLintContext.directory_packages_by_dir`** (new at D6c U1)
  are **INTERNAL** — not part of the public surface; consumers
  integrating with the file-context object should treat them as
  implementation detail. Cross-file rule callables consume them via
  the standard `@lint_rule`-decorated signature; the field shapes
  may change pre-1.0.

- **`LintEngine._build_directory_package_accumulator`** is
  similarly INTERNAL — the dual-view shape `(by_package,
  by_directory)` is the current accumulator contract for D6c's
  cross-file rule family; future rule families may extend the
  return shape.

#### Deferred to D6d

- `PACKAGE_NO_IMPORT_CYCLE` (the 26th buf BASIC rule; cross-file
  cycle-detection algorithm — DAG construction + cycle detection
  — not amenable to Arch-D accumulator pattern).
- `FIELD_NOT_REQUIRED` (proto2-only BASIC rule, not counted in
  protokit's 26-rule baseline; trivial single-unit add via existing
  `ElementKind.FIELD` check).
- R6 promotion to `error` severity (pending real-world experience
  with the leading-comment heuristic accuracy).
- R9b per-rule disable/enable CLI flag (`[severities] = "off"`
  is the current de-facto disable mechanism).
- `strict` profile rule enumeration.
- Option-aware pack expansion (R6 family successors) — the
  strategic differentiator path, gets its own delivery.
- `LintLocation` exhaustiveness contract decision.

### D6b — option-aware path + cross-language buf BASIC parity (0.3.0)

> **Audit-trail note:** The "17 of 18 buf BASIC rules" claim below
> was empirically corrected at D6c — buf BASIC totals 26 rules; D6b
> shipped 23 of 26 by literal `buf:` source_spec attribution (24
> effective with `naming/snake-case-fields` semantic-equivalence).
> See the D6c `#### Corrected` subsection above for the full audit
> trail.

D6b adds the first option-aware rules (R6 deprecated-replacement
family) + cross-language buf-BASIC parity (R7 PACKAGE_SAME_* family),
bringing `protokit lint` to **17 of 18 buf BASIC rules**. The 18th
(`package/same-directory`) defers to D6c — its cross-file rule kind
requires new ElementKind + LintLocation discriminant work scoped for
its own architectural delivery. Multi-language teams whose protos
have cross-file option disagreement will see NEW error-severity
findings on the upgrade; the pre-upgrade migration recipe below
covers the 4 demotion paths.

#### Added

- **R6 deprecated-replacement family** — 5 warning-severity rules in
  the `default` profile only: `options/deprecated-{enum,enum-value,
  field,message,method}-must-have-replacement-comment`. First
  option-aware rules + first leading-comment-introspection consumer.
  Rules fire when `*Options.deprecated = true` is set without a
  `[replaced-by: <X>]` leading-comment pointer. The `recommended`
  profile is untouched (R6 has no buf BASIC analogue); severity
  bounded to `warning` to contain the heuristic-regex blast radius.

- **R7 PACKAGE_SAME_\* family** — 7 ERROR-severity rules in BOTH
  `recommended` + `default` profiles, covering cross-language
  namespace consistency:
  - `package/same-go-package` → buf `PACKAGE_SAME_GO_PACKAGE`
  - `package/same-java-package` → buf `PACKAGE_SAME_JAVA_PACKAGE`
  - `package/same-csharp-namespace` → buf `PACKAGE_SAME_CSHARP_NAMESPACE`
  - `package/same-php-namespace` → buf `PACKAGE_SAME_PHP_NAMESPACE`
  - `package/same-ruby-package` → buf `PACKAGE_SAME_RUBY_PACKAGE`
  - `package/same-swift-prefix` → buf `PACKAGE_SAME_SWIFT_PREFIX`
  - `package/same-java-multiple-files` → buf `PACKAGE_SAME_JAVA_MULTIPLE_FILES`

  All-disagreers-fire semantics: every file in a package with a
  divergent value gets one finding per affected option. **Validated
  by U6's empirical parity gate** against 21 SHA-pinned buf v1.69.0
  NDJSON snapshots committed at U4a.

- **R9 `severities_unloaded_rule` category** — 5th value on
  `LintRuntimeWarning.category` Literal. **CLI-synthesized emit
  site MIGRATED** from `"unloaded_rule"` to
  `"severities_unloaded_rule"`; engine-synthesized emit site
  unchanged. Closes the D6a U9 KTD-2 accepted-conflation trip-wire
  so programmatic consumers can switch on `category` instead of
  matching the `"[tool.protokit.lint.severities]"` message substring.

- **Multi-file parity harness extension** at
  `tests/parity/conftest.py` — `BufFinding` NamedTuple +
  `parse_buf_recorded_snapshot()` + `run_protokit_lint_multi_file()`
  + `assert_parity_multi_file()`. Reusable by future multi-file
  rule families (D6c R8 candidate).

- **Empirical parity gate** at `tests/parity/test_parity_package_same.py`
  — 21 parametrized cases + 5 collection-time invariants R25(a-e);
  recorded-snapshot mode runs in the required `test` CI job (no
  BUF_BINARY dependency).

#### Fixed

- **CLI rule-pack idempotency at the BUILTIN_PACKS boundary.** When
  a user passes `--rule-pack=<pack>` for a pack now in BUILTIN_PACKS
  (post-U7), the engine's load_rule_pack short-circuits the second
  load (`engine.py:241-242`) but the CLI's `loaded_packs` list
  would still append a duplicate. That broke the R25 multi-pack
  provenance line's `zip(loaded_packs_tuple,
  _active_rule_ids_per_pack(...).values(), strict=True)` because
  the helper dict de-dups by `pack.__name__` while the tuple did
  not. Fix: dedup `loaded_packs` at CLI append time. Bug was
  unreachable pre-U7 (since `package_same` was not in BUILTIN_PACKS);
  surfaced by U7's idempotency regression tests at flip time.

#### Wire format

- `lint_json["schema_version"]` + `lint_sarif.runs[0].properties.lint_schema_version`
  bumped `"0.2"` → `"0.3"` (shipped at D6b U5). The bump is driven
  ONLY by R9's `LintRuntimeWarning.category` Literal widening per
  the refined bump-contract at `_builtin_lint.py:227-270` (closed
  Literal discriminators vs open severity-string ladders). New
  `rule_id` strings from R6 + R7 do NOT contribute additional
  bumps — `findings` is an additive list and consumers tolerate
  unknown rule_ids.

#### Behavior changes (defaults; demotable)

- **R6 family fires as `warning` on `default` profile only.**
  Teams using `--profile recommended` (the buf-parity default) see
  ZERO new R6 findings. Teams on `default` (or with custom profile
  composition that includes the R6 ruleset) will see deprecated-
  replacement warnings.

- **R7 family fires as `error` on both `recommended` and `default`
  profiles.** Multi-language teams running `protokit lint --profile
  recommended <inputs>` in CI will see NEW error-severity findings
  when cross-file option values disagree within a proto package
  (e.g., `go_package`, `java_package`, `csharp_namespace` differing
  across files in the same package). This is buf BASIC parity
  behavior; surfaces real cross-language config inconsistency.

#### Pre-upgrade migration recipe

Cross-language teams whose CI currently passes on protokit 0.2.0
with `--profile recommended` and whose protos have cross-file option
disagreement will see RED CI on first 0.3.0 invocation.

**Worst-case adoption math.** A 5-file package with disagreement
produces up to 5 × 7 = 35 findings. A 20-file no-package legacy
corpus where the `""`-namespace aggregation kicks in (proto files
without explicit `package` declarations get grouped into the
empty-package bucket and compared as one cross-file scope)
produces up to **140 findings** (20 × 7) on the upgrade. Plan
adoption sizing against the combined worst case for your repo.

**4 numbered demotion paths**, ranked by team situation (not by
"rightness"):

1. **Fix the disagreement** (when the disagreement is unintentional).
   R7 fires because option values differ across files in the same
   package — buf v1.69.0 parity behavior treats this as a correctness
   signal. Decide a canonical value per `option_attr` per package;
   update outlier files to match.

2. **Demote a specific R7 rule to `warning`** (per-rule severity
   escape hatch; suitable for "I want findings to remain visible
   but not fail CI"). Add to `pyproject.toml`:
   ```toml
   [tool.protokit.lint.severities]
   "package/same-go-package" = "warning"
   ```
   Multiple keys compose. Demoted rules still report findings but
   do not fail CI (under default `--min-severity error`). Demote
   to `info` for fully advisory output.

3. **Disable a specific R7 rule** (legitimate for INTENTIONAL
   disagreement that expresses team convention):
   ```toml
   [tool.protokit.lint.severities]
   "package/same-go-package" = "off"
   ```
   Legitimate when the disagreement is by design — e.g., a polyrepo
   where each `.proto` file ships in its own Go module has
   intentionally divergent `go_package` values; demoting
   `package/same-go-package` to `"off"` for this repo is the
   correct long-term answer, NOT a workaround. Disabled rules are
   invisible to downstream consumers of `lint_json`/`lint_sarif`;
   prefer demotion to `warning` when you want findings to remain
   visible.

4. **Pin to the prior minor version** (deferral fallback — last
   resort):
   ```toml
   # pyproject.toml or requirements.txt
   "protokit~=0.2.0"
   ```
   Reserves time to address R7 findings on the team's schedule.
   **Cost**: pinning forgoes future 0.3.x bug fixes for the rule
   families you already use. Prefer paths 1-3 for teams who plan to
   remain on protokit beyond one quarter; re-evaluate at each 0.3.x
   patch release.

**No `pyproject.toml`? Create a minimal one.** Paths 2-3 require a
`pyproject.toml` for the `[tool.protokit.lint.severities]` overlay.
Teams using `requirements.txt`-only Python tooling can add a 3-line
stub at the repo root:

```toml
[tool.protokit.lint.severities]
"package/same-go-package" = "warning"
```

protokit discovers `pyproject.toml` independently of pip/build
tooling — the file does not need to define a build system. Path 4
(version pin in `requirements.txt`) is the only `requirements.txt`-
only escape hatch.

**Accepted-tradeoff scenarios to plan for:**

- **`""`-package aggregation.** Proto files without an explicit
  `package` declaration get grouped into the empty-package bucket.
  On a 20-file no-package legacy corpus, all 7 R7 rules cross-
  compare every file against every other file in that bucket,
  producing the worst-case 140 findings. Mitigations: declare
  `package` on all protos (preferred — gives R7's per-package
  scope a chance to do useful work), OR demote PACKAGE_SAME_* per-
  rule via `[severities]` for known-no-package globs (combine with
  `exclude` for vendored paths).

- **Transitive-import supply chain.** R7 fires across the cross-
  package boundary when a third-party `import` brings in protos
  with divergent option values from your in-repo protos. The
  upstream change can trip your CI even though your repo didn't
  change. Mitigations: pin dependency versions in your build
  graph; OR demote PACKAGE_SAME_* when third-party imports
  introduce conflicts.

- **WKT enforcement.** Users with non-standard `google/protobuf/`
  vendoring (vendored well-known-type stubs with differing option
  values) may see surprise findings against vendored protos.
  Mitigations: `exclude` the vendored path, OR confirm vendoring
  aligns with upstream protobuf option values.

#### Upgrade notes (triage recipe)

1. Run `protokit lint --profile recommended <inputs>` against your
   protos.
2. If exit code 0: no migration needed; the bump is clean.
3. If R7 findings appear: choose one of the 4 demotion paths above
   per rule. Most teams will land on path 1 (fix) for unintentional
   disagreement and path 3 (`"off"` overlay) for intentional
   per-service divergence.
4. If R6 findings appear (default profile only): add `[replaced-by:
   <X>]` comments to deprecated fields / methods / enums, OR
   demote `options/deprecated-*` rules via `[severities]`
   (warning → info).
5. Re-run after applying demotion/fix; commit the updated
   `pyproject.toml` or proto fix.

#### Consumer migration (Python API)

- **`LintRuntimeWarning.category` is a CLOSED Literal DISCRIMINATOR.**
  The 5 enumerated values (`"rule_exception"`, `"unloaded_rule"`,
  `"severities_unloaded_rule"`, `"min_severity_relaxed"`,
  `"all_files_excluded"`) are the complete set; additions trigger a
  `schema_version` minor bump. Consumer switch statements should be
  exhaustive — contrast with `LintSeverity` ordering (an open ladder
  where additions do NOT trigger bumps).

- **`severities_unloaded_rule` is a value MIGRATION, not an
  ADDITION.** The 5th value is the 5th `LintRuntimeWarning.category`
  Literal entry, but the CLI-synthesized emit site MIGRATED from
  the existing `"unloaded_rule"` value; the engine-synthesized
  emit site is unchanged. Consumers switching on `category ==
  "unloaded_rule"` should AUDIT their existing branches — not just
  extend switch tables. The 0.2 → 0.3 `schema_version` bump IS the
  documented signal that consumer switch tables need re-checking.

- **`CompileResult.source_info_descriptors`** (new at D6b U2, the
  source-locations index built from `FileDescriptorSet` before
  `pool.Add()` discards `source_code_info`) is **INTERNAL** — not
  part of the public surface; consumers integrating with the
  compile-result object should treat it as implementation detail.
  R6's leading-comment introspection consumes it via the
  `leading_comment(source_info_descriptors, file_name, path)`
  free function at `protokit.schema.lint.rules.options._comments`.

#### Deferred to D6c

- `package/same-directory` (R8 — 18th buf BASIC rule; cross-file
  rule kind requires new ElementKind + LintLocation discriminant).
- R6 promotion to `error` severity (pending real-world experience
  with the leading-comment heuristic accuracy).
- `strict` profile rule enumeration.
- Per-rule disable/enable CLI flag (R9b) — `[severities] = "off"`
  in pyproject is the current de-facto disable mechanism.

### D6a — `protokit lint` rule library expansion + buf BASIC parity (0.2.0)

D6a grows `protokit lint` from the D2 `naming` canary (1 pack /
9 rules) into a 5-pack / 17-rule library covering buf BASIC parity
for single-language teams. Existing users upgrading from
`protokit 0.1.x` will see new ERROR-severity findings on
previously-green CI (matching buf's BASIC severity posture per
KD-9). Pin to `protokit~=0.1.0` (which means `>=0.1.0, <0.2.0`) if
you want to defer the upgrade; the demotion paths below cover the
common triage flows for users who choose to upgrade now.

- **`BUILTIN_PACKS` expansion (auto-loaded packs).** Four new
  packs join `naming` in the auto-load set: `enum`
  (`no-allow-alias`, `first-value-zero`), `imports`
  (`no-public`, `no-weak`, `unused`), `package` (`defined`,
  `directory-match`), and `file` (`syntax-specified`). Each rule
  is tagged with `source_spec="buf:<RULE_ID>"` for parity
  introspection; documented buf-parity divergences live in the
  rule docstrings (notably `file/syntax-specified` fires on both
  no-syntax AND explicit `syntax = "proto2";` files because the
  compiler emits `fdp.syntax == ""` for both). The auto-load
  expansion is gated on the `--no-builtin-rules` opt-out below.

- **Wire format — `schema_version` field.** `lint_json` output
  gains a top-level `"schema_version": "0.2"` key; `lint_sarif`
  gains `runs[].properties.lint_schema_version: "0.2"` (namespaced
  under SARIF's reserved property bag to coexist with the SARIF
  spec's own `version` field). The bump contract: this constant
  changes any time the JSON/SARIF wire shapes change in a way
  consumers need to detect. Absence of the key (older output) is
  the implicit "0.1" — consumers that need to support pre-0.2
  output should treat a missing `schema_version` as `"0.1"`. The
  JUnit `<system-out>` and human-stderr surfaces are unchanged.

- **Pyproject schema additions.** `[tool.protokit.lint]` accepts
  two new keys:
  - `no_builtin_rules` (bool, default `false`) — when `true`,
    skip loading `BUILTIN_PACKS` entirely. The `--rule-pack
    MODULE` flag (or future pyproject `rule_packs = [...]`)
    becomes load-bearing; without any user pack the engine has
    no rules and exits 2 via the existing `no-rules` error code.
  - `[tool.protokit.lint.severities]` (table; rule_id → severity
    string) — per-rule severity overrides applied AFTER profile
    composition. User overrides always win on collision via a
    post-compose dict-spread (`{**profile_overrides,
    **user_severities}`). Unknown rule_ids fire an `unloaded_rule`
    runtime warning naming each rule_id but do NOT exit error —
    the warning surfaces typos without blocking the lint run.

- **CLI flags.** `--no-builtin-rules` mirrors the pyproject key;
  parameter-source detection (`COMMANDLINE` / `ENVIRONMENT` /
  `DEFAULT_MAP`) drives precedence per the D5 pattern. `protokit
  lint --version` is new — prints `protokit <version> (parity:
  buf <pin>)` where the buf pin is `_BUF_PARITY_PIN` in
  `src/protokit/schema/lint/cli.py` (currently `v1.69.0`,
  cross-referenced with the parity CI job).

- **Profile names — protokit-native + buf aliases.** The primary
  protokit-native profile names are `essentials` (lightweight
  forward-placeholder), `recommended` (buf BASIC parity; the
  17-rule D6a set), and `default` (forward-placeholder for the
  D6b differentiator; structurally equal to `recommended` in
  D6a). Buf compatibility aliases resolve at the
  `_coerce_profile` input boundary in `_config.py`:
  `minimal → essentials`, `basic → recommended`. A user pack
  declaring `profiles=("basic",)` will never match — the alias
  resolves before pack profile-name lookup. Document this in
  custom rule packs.

- **Opt-out / demotion paths.** Pre-1.0 the version bump itself
  is the breaking-change signal; the four available demotion
  paths are:
  1. **Pin** — `protokit~=0.1.0` means `>=0.1.0, <0.2.0`, so
     pinned users are NOT auto-bumped.
  2. **Full opt-out** — `--no-builtin-rules` (CLI) or
     `[tool.protokit.lint] no_builtin_rules = true` (pyproject)
     skips `BUILTIN_PACKS` entirely. Pair with `--rule-pack
     MODULE` to supply a custom rule set; an empty rule set
     exits 2 via `no-rules`.
  3. **Global severity demotion** — `--min-severity=warning`
     (CLI) or `[tool.protokit.lint] min_severity = "warning"`
     (pyproject) raises the floor across all rules. This is the
     coarse hammer; finer control via the next option.
  4. **Per-rule demotion** —
     `[tool.protokit.lint.severities] "imports/unused" = "warning"`
     (or `"info"`) demotes one rule without touching the rest.
     Multiple keys compose. User overrides always win.

- **Upgrade notes.** The recommended triage path for an existing
  `protokit 0.1.x` user upgrading to `0.2.0`:
  1. Upgrade `protokit` (`pip install -U protokit` or equivalent).
  2. Run `protokit lint --format=json <inputs> | jq
     '.findings[] | {rule_id, severity, location}'` to enumerate
     the new findings.
  3. Decide per finding: fix the schema, or demote the rule. If
     a whole category is noise for your project (e.g.,
     `imports/unused` on third-party vendored protos), the
     pyproject `[severities]` table is the lowest-cost option;
     pair with `exclude` for vendored paths.
  4. For an emergency-revert, pin to `protokit~=0.1.0` and file
     an issue describing the false-positive — pre-1.0 is the
     right time to surface gaps in the rule heuristics.

- **Parity test infrastructure (advisory).** `tests/parity/`
  ships local fixtures + a pinned-buf CI job that runs against
  every PR. The job is **advisory (J2)** — failures surface as a
  yellow check, not a red block, so buf release shifts don't
  hold up unrelated PRs. A separate scheduled "buf release
  watcher" workflow opens a tracking issue weekly when upstream
  ships a newer stable release; pin bumps land as discrete
  reviewed PRs.

- **Public Surface (DRAFT) additions.** Four new rows in the
  README's Public Surface DRAFT table: protokit-native profile
  names, buf alias mapping, `lint_json` top-level
  `schema_version`, and SARIF `runs[].properties.lint_schema_version`.
  Output ordering (sorted by `(file, location, rule_id)` per
  KTD-6) is intentionally NOT listed as a Public Surface row —
  it is an implementation detail subject to change pre-1.0;
  consumers should not parse findings by positional invariants.

### Rationale (design decisions)

See `TODOS.md` for the full decision log. Summary:

- Package split: `message/` and `schema/` are sibling subpackages with
  no cross-dependency beyond `FieldPath` / `Warning`. Shared helpers
  live in the underscore-prefixed `_descriptors` and `_cli_utils`
  modules.
- Direction semantics: `Direction.FORWARD` / `Direction.BACKWARD`
  describe **which reader is at risk**, not which side of the schema
  changed. This keeps profile names (`CONSUMER_SAFE` etc.) aligned
  with what they filter.
- Plugin dispatch is fail-closed in the CLI: any plugin exception
  surfaces in `CompatibilityReport.warnings` and causes `protokit
  compat` to exit with code 2, so a broken custom policy never
  silently passes CI.

## 0.1.0 — 2026-04-07 (pre-rename snapshot)

Original `proto-differ` release — Python equivalent of Google's C++
`MessageDifferencer`. See git history at tag `v0.1.0` for the full
feature list; at a high level: 228 tests, structural message diffing,
cross-pool comparison, schema evolution detection, pytest hook, CLI.
