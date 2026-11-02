"""``options/field-behavior-consistent`` rule pack.

Single specimen of the "value-validation" template family. Validates
well-formedness of declared ``(google.api.field_behavior)`` annotation
lists on proto fields. Anchored to https://google.aip.dev/203.

Three violation arms, each its own ``violation_kind`` so SARIF agent-
native consumers can discriminate by
``finding.params['violation_kind']`` without parsing the rendered
message text (see the dict-shaped message-template pattern documented
under ``docs/solutions/best-practices/``).

- ``options/field-behavior-consistent/duplicate-value`` — the same
  FieldBehavior enum identifier appears 2+ times in the annotation
  list. One finding per duplicated value (NOT per duplicate
  occurrence), emitted in alphabetic-by-value order.
- ``options/field-behavior-consistent/unspecified-value`` — the
  zero value ``FIELD_BEHAVIOR_UNSPECIFIED`` appears in the list.
  AIP-203 forbids: "FIELD_BEHAVIOR_UNSPECIFIED must not be used".
- ``options/field-behavior-consistent/contradictory-pair`` — two
  values appear that are mutually exclusive under AIP-203 semantics.
  Curated set (5 pairs; inclusion criterion: per-value semantic
  guarantees are mutually exclusive under any valid AIP-203
  interpretation — no field can simultaneously be both):

  * ``(OPTIONAL, REQUIRED)`` — definitionally opposite.
  * ``(REQUIRED, OUTPUT_ONLY)`` — "user MUST provide" vs "server
    ignores user-provided values".
  * ``(INPUT_ONLY, OUTPUT_ONLY)`` — opposite directionality.
  * ``(IMMUTABLE, OUTPUT_ONLY)`` — IMMUTABLE permits create-time
    input; OUTPUT_ONLY forbids input always.
  * ``(IMMUTABLE, INPUT_ONLY)`` — IMMUTABLE means the value is
    visible in GET responses; INPUT_ONLY forbids responses.

  IDENTIFIER-based contradictions (e.g., ``(IDENTIFIER, OUTPUT_ONLY)``)
  are deliberately excluded from the curated set: AIP-203 says
  IDENTIFIER "conveys OUTPUT_ONLY in create contexts and IMMUTABLE
  in mutation contexts" — the contextual semantics make a hard
  contradiction claim harder to defend. Expanding the curated set is
  deferred pending corpus evidence; the R6 promotion and R9b per-rule
  disable surface that shipped alongside this rule did not expand it.

**Compile-time falsification finding:** protoxy compile-FAILS on
unknown enum identifiers (``= REQURIED``) and on out-of-enum numeric
literals (``= 999``). The "INVALID identifier" and "numeric out-of-enum"
violation classes are therefore unreachable at the lint stage. The
only reachable "invalid"-like case is the explicit
``FIELD_BEHAVIOR_UNSPECIFIED`` identifier, which surfaces normally
because it's a valid enum value with numeric ``0``. The third arm is
named ``unspecified-value`` (not ``invalid-value``) to reflect this
narrowed scope. Future protobuf releases that surface unknown enum
numbers differently would extend this contract; the
``resolve_enum_value_for_comparison`` helper already returns the raw
integer for unknown-number cases.

**Extension-access path:** the rule reads the extension through
:func:`protokit._extensions.rebind_options` and normalizes enum
numbers with
:func:`protokit.schema.lint._extension_access.resolve_enum_value_for_comparison`
— the bootstrap-pool ``Extensions[]`` accessor raises ``KeyError``
on dynamic-pool extension descriptors, so the re-read is
mandatory.
When the compile pool has no ``google.api.field_behavior``,
``pool.FindExtensionByName`` raises ``KeyError`` and the rule checks
nothing. For a field whose options hold bytes at 1052 that no extension
in the pool takes, it records a deduplicated ``extension_unresolved``
runtime warning, which makes the run incomplete (exit 2) since 0.17.0.

**Registration (0.5.0 delivery boundary):** the rule pack is
registered in ``BUILTIN_PACKS`` alongside ``deprecated_replacement``.
The rule was staged as dormant module-import code through earlier
units (the dormant-code-at-delivery-boundary discipline documented in
``docs/solutions/``) and the registration flipped at the
0.4.0 → 0.5.0 version bump.

**Profile placement:** ``severity=WARNING``, ``profiles=("default",)``
only. ``recommended``-profile users see ZERO new findings on upgrade
— conservative-launch posture matching the R6 leading-comment family.
Promotion to ``recommended`` is deferred pending corpus evidence; the
later buf-parity closure and the R6 promotion + R9b per-rule disable
surface did not promote this rule, so the conservative-launch posture
continues.

**Severity profile dispatch:** the three violation arms share a
uniform ``WARNING`` severity, implemented as a dict-shaped
``_SEVERITIES`` (matching the dict-shaped ``_MESSAGE_TEMPLATES``,
per :meth:`LintRuleSpec.__post_init__`'s shape-pairing invariant —
``severity`` and ``message_template`` must both be scalar or both
be dict; mismatch raises ``TypeError`` at module import). All three
arms share ``WARNING`` for the conservative-launch posture; the
dict shape supports per-arm severity divergence in the future
without touching the rule body.

References:

- AIP-203: https://google.aip.dev/203
- googleapis source:
  https://github.com/googleapis/googleapis/blob/master/google/api/field_behavior.proto
- See the project's design notes for the option-aware pack-expansion
  brainstorm and plan.
- Dict-template precedent:
  ``src/protokit/schema/lint/rules/package.py`` (R8b
  ``_R8B_MESSAGE_TEMPLATES``).
"""

from __future__ import annotations

import weakref
from collections import Counter
from collections.abc import Callable
from typing import TYPE_CHECKING

from protokit._extensions import _holds_field, options_of, rebind_options
from protokit.schema.lint._cli_utils import _safe_for_stderr
from protokit.schema.lint._engine_run_state import engine_for_ctx, per_run_state
from protokit.schema.lint._extension_access import (
    resolve_enum_value_for_comparison,
)
from protokit.schema.lint.decorator import lint_rule
from protokit.schema.lint.model import (
    ElementKind,
    FieldLintContext,
    LintRuntimeWarning,
    LintSeverity,
)

if TYPE_CHECKING:
    from protokit.schema.lint.engine import LintEngine

#: Per-finding parameter cap, mirroring the R7/R8 disciplines: each
#: ``params`` value is bounded so attacker-controlled identifier names
#: cannot inflate the rendered message size.
_PARAM_CAP = 500

#: Fully-qualified extension reference the rule resolves on the
#: descriptor pool. Pinned: the rule is bound to the canonical
#: googleapis extension name, NOT user-configurable. Users who want
#: rule-firing on a different extension write a ``custom/<suffix>``
#: rule via ``[[tool.protokit.lint.custom_annotation_rules]]`` (D6d
#: U1).
_FIELD_BEHAVIOR_EXTENSION: str = "google.api.field_behavior"

#: Rule_id constant — referenced from tests + the runtime warning
#: emission site so the string is single-sourced.
RULE_ID: str = "options/field-behavior-consistent"

#: Violation_kind arm constants.
_KIND_DUPLICATE: str = f"{RULE_ID}/duplicate-value"
_KIND_UNSPECIFIED: str = f"{RULE_ID}/unspecified-value"
_KIND_CONTRADICTORY: str = f"{RULE_ID}/contradictory-pair"

#: Dict-shaped ``message_template`` keyed by ``violation_kind``. Each
#: arm uses different placeholders, so the per-arm template carries
#: only the placeholders its arm populates. Pattern matches R8b's
#: dict-template precedent.
_MESSAGE_TEMPLATES: dict[str, str] = {
    _KIND_DUPLICATE: (
        'Field "{field_name}" has duplicate (google.api.field_behavior) '
        '= {value} entries.'
    ),
    _KIND_UNSPECIFIED: (
        'Field "{field_name}" has (google.api.field_behavior) = '
        '{value}; AIP-203 forbids FIELD_BEHAVIOR_UNSPECIFIED.'
    ),
    _KIND_CONTRADICTORY: (
        'Field "{field_name}" has contradictory '
        '(google.api.field_behavior) entries: {value_a} and {value_b}.'
    ),
}

#: Dict-shaped severity — the LintRuleSpec ``__post_init__`` requires
#: ``severity`` and ``message_template`` to share shape. All three
#: arms share ``WARNING`` (uniform-severity per-arm dict), matching
#: the conservative-launch posture committed in R6 of the D6d
#: brainstorm. Per-arm severity divergence is a deferred future
#: option — if downstream evidence emerges that ``unspecified-value``
#: deserves ``ERROR`` while contradictory pairs stay ``WARNING``, the
#: dict shape supports the split without touching the rule body.
_SEVERITIES: dict[str, LintSeverity] = {
    _KIND_DUPLICATE: LintSeverity.WARNING,
    _KIND_UNSPECIFIED: LintSeverity.WARNING,
    _KIND_CONTRADICTORY: LintSeverity.WARNING,
}

#: AIP-203-anchored contradictory pairs. Each pair is stored
#: alphabetically (``a < b``) so the emission ordering is independent
#: of proto source order. See module docstring for inclusion criteria.
_CONTRADICTORY_PAIRS: frozenset[tuple[str, str]] = frozenset(
    {
        ("OPTIONAL", "REQUIRED"),
        ("OUTPUT_ONLY", "REQUIRED"),
        ("INPUT_ONLY", "OUTPUT_ONLY"),
        ("IMMUTABLE", "OUTPUT_ONLY"),
        ("IMMUTABLE", "INPUT_ONLY"),
    }
)
# Structural enforcement of the alphabetic-storage convention — a
# non-alphabetic tuple (e.g., ("REQUIRED", "OPTIONAL")) would cause
# value_a/value_b to flip in emitted params depending on proto source
# order, breaking the order-invariance contract. Fires at module
# import time so a malformed addition fails CI immediately.
assert all(a < b for a, b in _CONTRADICTORY_PAIRS), (
    "_CONTRADICTORY_PAIRS tuples must be alphabetically sorted "
    "(a < b). Mis-ordered pairs flip value_a/value_b in emitted params."
)

#: The zero-value identifier the rule flags as ``unspecified-value``.
_UNSPECIFIED_VALUE: str = "FIELD_BEHAVIOR_UNSPECIFIED"

# Per-engine + per-run dedup map for unresolved-extension warnings, read
# through :func:`~protokit.schema.lint._engine_run_state.per_run_state`.
# That helper owns the isolation and reset mechanics; the leak it closes
# is a second ``engine.run()`` on the same engine silently emitting zero
# warnings while the unresolved-extension condition still holds (ce:review
# COR-1 / ADV-1).
_UNRESOLVED_SEEN: weakref.WeakKeyDictionary[LintEngine, tuple[int, set[tuple[str, str]]]] = (
    weakref.WeakKeyDictionary()
)


def _emit_unresolved_extension(ctx: FieldLintContext) -> None:
    """Emit a deduplicated ``extension_unresolved`` runtime warning.

    Matches the synthetic ``custom/<suffix>`` rule's emission shape
    but uses the ``"extension_unresolved"`` Literal value (engine-
    emitted, for built-in option-aware rules whose depended-on
    extension is absent from the compile set).

    Dedup is keyed by ``(rule_id, file_name)`` within a per-engine,
    per-run set: the value held in :data:`_UNRESOLVED_SEEN` is the
    tuple ``(id(engine._runtime_warnings), dedup_set)``. On each
    ``engine.run()`` entry the engine assigns a fresh list to
    ``_runtime_warnings`` (engine.py:418), so a stale tuple whose
    ``id`` no longer matches the engine's current list signals a NEW
    run, and the dedup set is reset. This handles both cross-engine
    isolation (via ``WeakKeyDictionary``) and cross-run isolation
    on the same engine (via the id-mismatch detection) without
    needing a public engine-side reset hook.
    """
    engine = engine_for_ctx(ctx, RULE_ID)
    seen = per_run_state(_UNRESOLVED_SEEN, engine, set)
    file_name = ctx.file.name
    dedup_key = (RULE_ID, file_name)
    if dedup_key in seen:
        return
    seen.add(dedup_key)
    safe_rule_id = _safe_for_stderr(RULE_ID)[:_PARAM_CAP]
    safe_option = _safe_for_stderr(_FIELD_BEHAVIOR_EXTENSION)[:_PARAM_CAP]
    safe_file = _safe_for_stderr(file_name)[:_PARAM_CAP]
    engine._runtime_warnings.append(
        LintRuntimeWarning(
            category="extension_unresolved",
            rule_id=safe_rule_id,
            message=(
                f"rule {safe_rule_id!r} skipped on file {safe_file!r}: "
                f"extension {safe_option!r} is not registered in the "
                f"compile pool"
            ),
        ),
    )


@lint_rule(
    rule_id=RULE_ID,
    severity=_SEVERITIES,
    profiles=("default",),
    element=ElementKind.FIELD,
    message_template=_MESSAGE_TEMPLATES,
    source_spec="https://google.aip.dev/203",
)
def check_field_behavior_consistent(ctx: FieldLintContext) -> None:
    """Fire on duplicate, unspecified, or contradictory FieldBehavior values.

    Walks the field's ``(google.api.field_behavior)`` repeated
    extension. If the extension is not registered in the compile
    pool, skips the field, recording ``extension_unresolved`` only
    when its options hold bytes at 1052 that no pool extension takes.
    Otherwise, reads all annotated values, normalizes enum
    numbers to identifier-string names via the U1
    ``resolve_enum_value_for_comparison`` helper, then runs three
    checks emitted in alphabetic-by-violation_kind order:

    1. ``contradictory-pair`` (c) — any of the 5 curated pairs
       both present.
    2. ``duplicate-value`` (d) — any value present 2+ times.
    3. ``unspecified-value`` (u) — ``FIELD_BEHAVIOR_UNSPECIFIED``
       present.

    Each finding's ``params`` includes ``field_name`` plus arm-
    specific keys (``value`` for duplicate/unspecified; ``value_a``,
    ``value_b`` for contradictory-pair). All identifier strings are
    bounded by ``_PARAM_CAP`` (500 chars) per the R7/R8 attacker-
    string-bound discipline.
    """
    pool = ctx.pool
    try:
        ext_desc = pool.FindExtensionByName(_FIELD_BEHAVIOR_EXTENSION)
    except KeyError:
        _record_skip_if_annotated(ctx)
        return

    parsed = rebind_options(options_of(ctx.field), ext_desc)
    raw_values = list(parsed.Extensions[ext_desc])
    if not raw_values:
        return

    names = [resolve_enum_value_for_comparison(ext_desc, v) for v in raw_values]
    safe_field = _safe_for_stderr(ctx.field.name)[:_PARAM_CAP]

    # 1. contradictory-pair — alphabetic-by-(value_a, value_b) ordering.
    fired_pairs: list[tuple[str, str]] = []
    present: set[str] = {n for n in names if isinstance(n, str)}
    for pair in _CONTRADICTORY_PAIRS:
        a, b = pair  # already alphabetic-sorted at construction
        if a in present and b in present:
            fired_pairs.append((a, b))
    fired_pairs.sort()
    for value_a, value_b in fired_pairs:
        safe_a = _safe_for_stderr(value_a)[:_PARAM_CAP]
        safe_b = _safe_for_stderr(value_b)[:_PARAM_CAP]
        ctx.emit(
            violation_kind=_KIND_CONTRADICTORY,
            params={
                "field_name": safe_field,
                "value_a": safe_a,
                "value_b": safe_b,
            },
        )

    # 2. duplicate-value — one finding per duplicated value (NOT per
    # duplicate occurrence). Alphabetic-by-value ordering.
    name_counts = Counter(n for n in names if isinstance(n, str))
    duplicates = sorted(n for n, count in name_counts.items() if count > 1)
    for dup in duplicates:
        safe_dup = _safe_for_stderr(dup)[:_PARAM_CAP]
        ctx.emit(
            violation_kind=_KIND_DUPLICATE,
            params={
                "field_name": safe_field,
                "value": safe_dup,
            },
        )

    # 3. unspecified-value — single finding when present.
    if _UNSPECIFIED_VALUE in present:
        safe_unspec = _safe_for_stderr(_UNSPECIFIED_VALUE)[:_PARAM_CAP]
        ctx.emit(
            violation_kind=_KIND_UNSPECIFIED,
            params={
                "field_name": safe_field,
                "value": safe_unspec,
            },
        )


#: Pack tuple — exposes the single rule for ``LintEngine.load_rule_pack``.
RULES: tuple[Callable[..., None], ...] = (check_field_behavior_consistent,)


# Appended below the rule, not beside it: published docs cite this file's
# lines, so new code goes after the last of them.

#: ``google.api.field_behavior``'s field number in ``google.protobuf.FieldOptions``.
_FIELD_BEHAVIOR_NUMBER: int = 1052


def _record_skip_if_annotated(ctx: FieldLintContext) -> None:
    """Record ``extension_unresolved`` only for a field the rule could have checked (V35).

    The compile pool has no ``google.api.field_behavior``, so the rule checks
    nothing on this field. That is a skip only when the field's options hold
    bytes at 1052 that no extension in the pool takes. Without them the field
    carries no annotation to check, and bytes another extension takes are that
    option's, which this rule never reads. Until 0.17.0 the rule recorded the
    skip for every file in such a pool, which kept the category out of the
    analysis-incomplete gate: nearly every run would have exited 2.
    """
    if _holds_field(options_of(ctx.field), _FIELD_BEHAVIOR_NUMBER) and not _number_taken(ctx):
        _emit_unresolved_extension(ctx)


def _number_taken(ctx: FieldLintContext) -> bool:
    """Whether an extension in the compile pool takes field 1052 of ``FieldOptions``."""
    try:
        field_options = ctx.pool.FindMessageTypeByName("google.protobuf.FieldOptions")
        ctx.pool.FindExtensionByNumber(field_options, _FIELD_BEHAVIOR_NUMBER)
    except KeyError:  # no descriptor.proto in the pool, or nothing at 1052
        return False
    return True
