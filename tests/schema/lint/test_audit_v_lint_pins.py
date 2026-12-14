"""Regression pins for deferred lint audit findings (family V, lint).

Every ``xfail`` in this module pins a LIVE defect that a later release owns.
Each pin is
``@pytest.mark.xfail(strict=True, raises=...)`` on the test function itself,
with a ``reason`` that begins with the finding ID and names the owning release.
The suite stays green while the defect exists and the pin flips to a hard
failure (XPASS under strict mode) the day the mechanism is fixed, so a fix
cannot land silently and no pin can rot into a permanently-red test.

Each pin asserts the correct outcome, and ``raises=`` names the exception that
was observed with ``--runxfail --tb=line`` under both protobuf backends. Every
run goes through ``CliRunner.invoke(..., catch_exceptions=False)``, so a crash
in the command is its own exception and never an exit code a pin could mistake
for the defect. A passing control sits beside every pin and shares its
construction: a red control says the harness broke, a red pin says the defect
moved.

V35 and V36 were the class V33 belonged to before 0.15.1 closed it: a
``LintRuntimeWarning`` category that means *a selected rule did not run*, on a
run that still exited by its findings alone. 0.17.0 closed both. The two
categories joined ``protokit._trust.INCOMPLETE_ANALYSIS_CATEGORIES``, so
``protokit lint`` exits 2 with ``error[lint-analysis-incomplete]:`` for them as
it does for ``rule_exception``, ``unloaded_rule`` and ``all_files_excluded``.
Their pins are un-marked and stay as regression tests, beside the tests that
hold each half of the fix.

Pinned here:

* **V35** — ``extension_unresolved``, closed in 0.17.0.
  ``options/field-behavior-consistent`` is in the ``default`` profile, which is
  also the profile a bare ``protokit lint`` runs. It looks
  ``google.api.field_behavior`` up in the compile pool. In 0.16.0, when the
  inputs never defined that extension, it recorded the warning and returned
  without checking anything, so a plain schema printed "rule ... skipped" and
  exited 0. Now it records the skip only for a field whose options hold bytes
  at the extension's number (1052) that no extension in the pool takes, and
  the skip gates. The pin is the implication "a run that records the skip
  exits 2", which holds both ways; the tests below it hold each half: a plain
  schema records nothing and exits 0, and a descriptor set that carries the
  annotation without its extension exits 2.
* **V36** — ``custom_annotation_extension_unresolved``, closed in 0.17.0. A
  ``[[tool.protokit.lint.custom_annotation_rules]]`` entry whose ``option``
  names no extension in the compile pool (written in the parenthesised
  ``.proto`` form, misspelled, or defined in a file that was never compiled)
  is skipped the same way. The user configured that rule at
  ``severity = "error"``, and a method without the annotation is exactly what
  it reports, so in 0.16.0 a schema that violated it exited 0. The pin asserts
  exit 2 for both spellings, and the ``--min-severity`` pair below asserts that
  the gate follows the rules the profile selects, not what that floor shows.
  The worked example's own test,
  ``test_parenthesized_option_skips_the_rule_and_exits_2_v36`` in
  ``tests/schema/lint/cli/test_d6d_custom_annotation_example.py``, holds the
  same exit code for the README's example.
* **C13-C2** — a presence-only custom annotation rule on a ``repeated``
  option. ``HasExtension`` refuses a repeated extension, so every element is
  a ``rule_exception`` and the run exits 2 without the finding the rule
  exists to report. Owner U24 (0.17.0).
* **Lint rule-pack load** (no finding ID; maintainer ruling of 2026-10-12) — a
  ``--rule-pack`` whose ``RULES`` calls ``sys.exit(0)`` while it is read ends
  the run with exit 0, on a schema with an error-level finding. Owner U24
  (0.17.0).
* **C02-C2 lint twin** — a custom annotation rule whose ``option`` is a
  sub-field path (``acme.v1.rules.max``). Pure-Python resolves that name to
  the sibling file-scope extension ``acme.v1.max``, and the rule reports from
  it. Pure-Python only, because upb does not resolve the name.
  ``protokit.options._extension_named`` guards ``get_option_value`` against
  this, and the lint closure has no such guard. Owner U24 (0.17.0).

``tests/meta/test_doc_claims.py`` measures the same two categories from the
other side (``test_sarif_execution_successful_follows_the_gated_categories``):
SARIF ``executionSuccessful`` is ``false`` for each gated one.

The V36 and later runs pass ``--no-builtin-rules`` so the custom rule is the only rule
selected and the exit code has one cause. Under ``recommended`` the import that
supplies the option is itself reported by ``imports/unused`` (U20-2, pinned in
``test_audit_u20_buf_parity_pins.py``), which would turn every run here into an
exit 1 that says nothing about the custom rule.
"""

from __future__ import annotations

import json
import sys
import textwrap
import types
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner, Result
from google.protobuf import descriptor_pb2
from google.protobuf.internal import api_implementation

from protokit.schema.lint.cli import main as lint_main
from tests.schema.lint.cli._helpers import runtime_warnings_from_json

_ANALYSIS_INCOMPLETE = "error[lint-analysis-incomplete]:"


def _write_tree(root: Path, sources: dict[str, str]) -> None:
    """Write ``sources`` (POSIX-relative name -> text) under ``root``."""
    for name, text in sources.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def _lint(*args: str) -> Result:
    """Run ``protokit lint --format json`` in-process and return the result.

    ``catch_exceptions=False`` lets an unhandled exception escape as itself
    instead of being folded into ``exit_code == 1``.
    """
    return CliRunner().invoke(lint_main, [*args, "--format", "json"], catch_exceptions=False)


def _payload(result: Result) -> dict[str, Any]:
    """The JSON report on stdout (``result.output`` would mix stderr in)."""
    return json.loads(result.stdout)


def _skips(result: Result, category: str) -> list[dict[str, Any]]:
    """Runtime warnings of ``category`` in the rendered report."""
    return [w for w in runtime_warnings_from_json(result.stdout) if w["category"] == category]


def _outcome(result: Result) -> str:
    """What the run did, on one line, for an assertion message."""
    return f"exit {result.exit_code}; stderr={result.stderr!r}; stdout={result.stdout!r}"


# ---------------------------------------------------------------------------
# V35 — extension_unresolved: a built-in rule that never ran, exit 0
# ---------------------------------------------------------------------------

_USER_PATH = "acme/v1/user.proto"
_FIELD_BEHAVIOR_PATH = "google/api/field_behavior.proto"

#: A plain schema: no options, no imports, nothing any ``default`` rule reports.
_USER = """\
syntax = "proto3";

package acme.v1;

message User {
  string name = 1;
}
"""

#: The part of googleapis' ``google/api/field_behavior.proto`` that defines the
#: extension ``options/field-behavior-consistent`` reads.
_FIELD_BEHAVIOR = """\
syntax = "proto3";

package google.api;

import "google/protobuf/descriptor.proto";

enum FieldBehavior {
  FIELD_BEHAVIOR_UNSPECIFIED = 0;
  OPTIONAL = 1;
  REQUIRED = 2;
}

extend google.protobuf.FieldOptions {
  repeated FieldBehavior field_behavior = 1052;
}
"""


def _lint_user_schema(
    root: Path, *, define_extension: bool, exclude: str = "google/**"
) -> Result:
    """``protokit lint --profile default`` on the plain ``User`` schema.

    Both files are always written; ``define_extension`` only decides whether
    the file that defines ``google.api.field_behavior`` is among the inputs,
    and so whether the extension is in the compile pool. That is the one
    variable between the V35 pin and its control.

    ``exclude`` keeps the vendored file's own findings out of the report. The
    default pattern matches nothing when that file is not an input.
    """
    _write_tree(root, {_USER_PATH: _USER, _FIELD_BEHAVIOR_PATH: _FIELD_BEHAVIOR})
    inputs = [str(root / _USER_PATH)]
    if define_extension:
        inputs.append(str(root / _FIELD_BEHAVIOR_PATH))
    flags = ("--no-config", "--profile", "default", "--exclude", exclude)
    return _lint(*flags, "--proto", *inputs, "-I", str(root))


def test_v35_resolved_extension_skips_nothing_and_exits_0_control(tmp_path: Path) -> None:
    """With the extension in the pool the rule runs, and exit 0 is the whole story."""
    result = _lint_user_schema(tmp_path, define_extension=True)
    payload = _payload(result)
    assert payload["runtime_warnings"] == [], _outcome(result)
    assert payload["findings"] == [], _outcome(result)
    assert result.exit_code == 0, _outcome(result)


def test_an_already_gated_skip_exits_2_through_this_harness_control(tmp_path: Path) -> None:
    """A category the gate does cover is observed as exit 2 by this harness.

    Shared by the V35 and V36 pins: it shows the outcome they assert is
    reachable through ``_lint`` today, with the report still rendered first.
    """
    result = _lint_user_schema(tmp_path, define_extension=False, exclude="**")
    assert len(_skips(result, "all_files_excluded")) == 1, _outcome(result)
    assert result.exit_code == 2, _outcome(result)
    assert _ANALYSIS_INCOMPLETE in result.stderr, _outcome(result)


def test_v35_a_run_that_records_the_field_behavior_rule_skipped_exits_2(tmp_path: Path) -> None:
    """A plain schema under the default profile: a recorded skip exits 2.

    In 0.16.0 the rule recorded a skip here and the run exited 0.
    """
    result = _lint_user_schema(tmp_path, define_extension=False)
    skipped = _skips(result, "extension_unresolved")
    # Exactly the two fixed outcomes: the skip is recorded and gated, or nothing
    # is skipped and the run is clean. An exit 2 with no skip on the report (a
    # compile that failed) is neither.
    gated = result.exit_code == 2 and bool(skipped)
    nothing_skipped = result.exit_code == 0 and not skipped
    assert gated or nothing_skipped, (
        f"the report records a rule that did not run "
        f"({[w['message'] for w in skipped]}) and the run did not exit 2: {_outcome(result)}"
    )


def test_v35_a_plain_schema_records_no_skip_and_exits_0(tmp_path: Path) -> None:
    """A schema that cannot carry the annotation has nothing to check.

    The pin above passes either way: a skip recorded and gated is exit 2, which
    it accepts. So it would not notice the rule recording a skip on every schema
    again, which with the category gated would exit 2 on almost every run. This
    test does: the same plain schema records nothing and exits 0.
    """
    result = _lint_user_schema(tmp_path, define_extension=False)
    assert _skips(result, "extension_unresolved") == [], _outcome(result)
    assert result.exit_code == 0, _outcome(result)


#: ``(google.api.field_behavior) = REQUIRED`` as a ``FieldOptions`` record: field
#: 1052, varint, value 2; and the same list packed. Only a descriptor set can
#: carry one without the file that declares the extension: ``protoc`` refuses an
#: annotation it cannot resolve.
_FIELD_BEHAVIOR_RECORDS = {"varint": bytes.fromhex("e04102"), "packed": bytes.fromhex("e2410102")}


def _write_set_annotated_without_the_extension(root: Path, record: bytes) -> Path:
    """The plain ``User`` schema as a descriptor set, ``name``'s options holding ``record``.

    The set holds one file. It declares no extension and imports nothing, so it
    loads cleanly and ``google.api.field_behavior`` does not resolve in lint's
    pool.
    """
    file = descriptor_pb2.FileDescriptorProto(name=_USER_PATH, package="acme.v1", syntax="proto3")
    field = file.message_type.add(name="User").field.add(
        name="name",
        number=1,
        json_name="name",
        type=descriptor_pb2.FieldDescriptorProto.TYPE_STRING,
        label=descriptor_pb2.FieldDescriptorProto.LABEL_OPTIONAL,
    )
    field.options.MergeFromString(record)
    path = root / "user.binpb"
    path.write_bytes(descriptor_pb2.FileDescriptorSet(file=[file]).SerializeToString())
    return path


@pytest.mark.parametrize(
    "record", list(_FIELD_BEHAVIOR_RECORDS.values()), ids=list(_FIELD_BEHAVIOR_RECORDS)
)
def test_v35_an_annotation_whose_extension_is_not_in_the_pool_exits_2(
    tmp_path: Path, record: bytes
) -> None:
    """The field is annotated and the rule cannot read it: a skip that gates.

    0.16.0 recorded this skip too and exited 0.
    """
    path = _write_set_annotated_without_the_extension(tmp_path, record)
    result = _lint("--no-config", "--profile", "default", str(path))
    skipped = _skips(result, "extension_unresolved")
    rule_ids = [w["rule_id"] for w in skipped]
    assert rule_ids == ["options/field-behavior-consistent"], _outcome(result)
    assert _USER_PATH in skipped[0]["message"], _outcome(result)
    assert result.exit_code == 2, _outcome(result)
    assert _ANALYSIS_INCOMPLETE in result.stderr, _outcome(result)


def test_v35_sarif_and_junit_report_the_skipped_rule_as_incomplete(tmp_path: Path) -> None:
    """The verdict every renderer states follows the gate, not only the exit code."""
    path = _write_set_annotated_without_the_extension(tmp_path, _FIELD_BEHAVIOR_RECORDS["varint"])
    flags = ["--no-config", "--profile", "default", str(path), "--format"]
    sarif = CliRunner().invoke(lint_main, [*flags, "sarif"], catch_exceptions=False)
    invocation = json.loads(sarif.stdout)["runs"][0]["invocations"][0]
    assert invocation["executionSuccessful"] is False, _outcome(sarif)
    junit = CliRunner().invoke(lint_main, [*flags, "junit"], catch_exceptions=False)
    assert 'classname="analysis-incomplete"' in junit.stdout, _outcome(junit)
    assert 'name="rule-did-not-run-1"' in junit.stdout, _outcome(junit)
    assert (sarif.exit_code, junit.exit_code) == (2, 2), (_outcome(sarif), _outcome(junit))


#: A schema that declares its own ``FieldOptions`` extension at 1052. Its fields'
#: options hold bytes at 1052, and they are ``sensitivity``'s, not
#: ``google.api.field_behavior``'s.
_OWN_1052 = """\
syntax = "proto3";

package acme.v1;

import "google/protobuf/descriptor.proto";

extend google.protobuf.FieldOptions {
  int32 sensitivity = 1052;
}

message User {
  string name = 1 [(sensitivity) = 3];
}
"""


def test_v35_bytes_another_extension_takes_at_1052_record_no_skip(tmp_path: Path) -> None:
    """Field 1052 holds whatever extension the pool declares there.

    ``google.api.field_behavior`` is not in the pool, but ``acme.v1.sensitivity``
    takes its number, so the bytes are that option's and the rule has nothing it
    could check. ``protoc`` compiles this, so ``--proto`` reaches it.

    ``imports/unused`` is off because it reports an import used only through an
    option (U20-2, pinned in ``test_audit_u20_buf_parity_pins.py``), which would
    make this an exit 1 that says nothing about the skip.
    """
    _write_tree(tmp_path, {_USER_PATH: _OWN_1052})
    flags = ("--no-config", "--profile", "default", "--disable-rule", "imports/unused")
    result = _lint(*flags, "--proto", str(tmp_path / _USER_PATH), "-I", str(tmp_path))
    assert _skips(result, "extension_unresolved") == [], _outcome(result)
    assert result.exit_code == 0, _outcome(result)


# ---------------------------------------------------------------------------
# V36 — custom_annotation_extension_unresolved: a configured rule that never
# ran exits 2 (0.16.0: exit 0 on a schema that violates it)
# ---------------------------------------------------------------------------

_AUDIT_OPTION = "acme.v1.audit_level"
_CUSTOM_RULE = "custom/audit-required"

#: Defines the method option the custom rule requires.
_AUDIT = """\
syntax = "proto3";

package acme.v1;

import "google/protobuf/descriptor.proto";

extend google.protobuf.MethodOptions {
  string audit_level = 50001;
}
"""

#: One method carries the option and one does not. The second is the violation
#: an ``audit-required`` rule exists to report.
_SERVICE = """\
syntax = "proto3";

package acme.v1;

import "acme/v1/audit.proto";

message PingRequest {}
message PingResponse {}

service PingService {
  rpc Audited(PingRequest) returns (PingResponse) {
    option (acme.v1.audit_level) = "high";
  }
  rpc Unaudited(PingRequest) returns (PingResponse);
}
"""

#: ``option`` spellings that name no extension in the compile pool. The first
#: is the ``.proto``-source form the worked example's pyproject warns against;
#: the second stands for a typo or a defining file that was never compiled.
_UNRESOLVED_OPTIONS = (f"({_AUDIT_OPTION})", "acme.v1.no_such_option")
_UNRESOLVED_IDS = ("parenthesised-option", "option-not-in-the-pool")


def _lint_audited_service(
    root: Path, option: str, *extra: str, severity: str = "error", builtin_rules: bool = False,
    service: str | None = None,
) -> Result:
    """Lint ``PingService`` with one custom annotation rule, at ``severity``.

    ``option`` is the only variable between the V36 pins and their control.
    ``--no-builtin-rules`` leaves the custom rule as the only rule selected
    (see the module docstring) unless ``builtin_rules``. ``service`` replaces
    the schema's source. ``extra`` flags follow the inputs.
    """
    proto_root = root / "proto"
    _write_tree(proto_root, {
        "acme/v1/audit.proto": _AUDIT, "acme/v1/service.proto": service or _SERVICE,
    })
    config = root / "pyproject.toml"
    config.write_text(
        textwrap.dedent(
            f"""\
            [[tool.protokit.lint.custom_annotation_rules]]
            rule_suffix   = "audit-required"
            option        = "{option}"
            element_kinds = ["method"]
            severity      = "{severity}"
            """
        ),
        encoding="utf-8",
    )
    flags = ("--config", str(config), *(() if builtin_rules else ("--no-builtin-rules",)))
    schema = str(proto_root / "acme/v1/service.proto")
    return _lint(*flags, "--proto", schema, "-I", str(proto_root), *extra)


def test_v36_resolved_custom_rule_reports_the_violation_and_exits_1_control(
    tmp_path: Path,
) -> None:
    """Spelled so it resolves, the rule runs: the schema violates it, exit 1."""
    result = _lint_audited_service(tmp_path, _AUDIT_OPTION)
    payload = _payload(result)
    assert [(f["rule_id"], f["severity"], f["violation_kind"]) for f in payload["findings"]] == [
        (_CUSTOM_RULE, "error", "custom-annotation-absent")
    ], _outcome(result)
    assert payload["findings"][0]["location"].endswith("PingService/Unaudited"), _outcome(result)
    assert payload["runtime_warnings"] == [], _outcome(result)
    assert result.exit_code == 1, _outcome(result)


@pytest.mark.parametrize("option", _UNRESOLVED_OPTIONS, ids=_UNRESOLVED_IDS)
def test_v36_unresolved_custom_rule_is_skipped_and_recorded_control(
    tmp_path: Path, option: str
) -> None:
    """The premise of the pin: the same schema, and the rule reports nothing.

    Says nothing about the exit code, so it passes whether or not the category
    is gated. If it fails, the pin below has lost the skip it is about and needs
    re-triage: accepting the parenthesised spelling, for one, would run the
    rule and leave that pin failing on an exit 1 it was never written for.
    """
    result = _lint_audited_service(tmp_path, option)
    payload = _payload(result)
    assert payload["findings"] == [], _outcome(result)
    assert [(w["category"], w["rule_id"]) for w in payload["runtime_warnings"]] == [
        ("custom_annotation_extension_unresolved", _CUSTOM_RULE)
    ], _outcome(result)


@pytest.mark.parametrize("option", _UNRESOLVED_OPTIONS, ids=_UNRESOLVED_IDS)
def test_v36_unresolved_error_severity_custom_rule_exits_2(tmp_path: Path, option: str) -> None:
    """The one rule the user configured did not run; that is not a clean run.

    In 0.16.0 the schema that violates the rule exited 0.
    """
    result = _lint_audited_service(tmp_path, option)
    # The skip has to be on the report: an exit 2 from anything else (a compile
    # that failed, a usage error) is not this finding being fixed.
    assert _skips(result, "custom_annotation_extension_unresolved"), _outcome(result)
    assert result.exit_code == 2, (
        f"custom rule with option {option!r} cannot have run, and the run did not exit 2: "
        f"{_outcome(result)}"
    )
    assert _ANALYSIS_INCOMPLETE in result.stderr, _outcome(result)


def test_v36_a_selected_rule_that_skipped_exits_2_whatever_min_severity_hides(
    tmp_path: Path,
) -> None:
    """The gate follows the rules the profile selects.

    A warning-level rule under ``--min-severity error`` still runs; the floor
    only drops its findings from view (the control below shows them dropped).
    So when it cannot run, that is still a selected rule that did not run.
    """
    result = _lint_audited_service(
        tmp_path, _UNRESOLVED_OPTIONS[1], "--min-severity", "error", severity="warning"
    )
    assert _skips(result, "custom_annotation_extension_unresolved"), _outcome(result)
    assert result.exit_code == 2, _outcome(result)
    assert _ANALYSIS_INCOMPLETE in result.stderr, _outcome(result)


def test_v36_min_severity_hides_a_resolved_rules_findings_and_exits_0_control(
    tmp_path: Path,
) -> None:
    """The same rule spelled right: it runs, ``--min-severity`` hides its finding."""
    result = _lint_audited_service(
        tmp_path, _AUDIT_OPTION, "--min-severity", "error", severity="warning"
    )
    payload = _payload(result)
    assert (payload["findings"], payload["filtered_count"]) == ([], 1), _outcome(result)
    assert payload["runtime_warnings"] == [], _outcome(result)
    assert result.exit_code == 0, _outcome(result)


# ---------------------------------------------------------------------------
# C13-C2 — a presence-only custom annotation rule on a ``repeated`` option
#
# Pinned 2026-10-17, owned by U24 (0.17.0). The synthetic rule's closure asks
# ``parsed.HasExtension(ext_desc)``, which protobuf refuses for a repeated
# extension (upb: "Field is repeated. A singular method is required.";
# pure-Python: '"acme.v1.tags" is repeated.'). Every method is then a
# ``rule_exception``, the rule reports nothing, and the run exits 2 with
# ``error[lint-analysis-incomplete]`` on a schema whose ``Bare`` method plainly
# lacks the option. How a repeated option should count as present is not
# designed: the pin accepts the rule running (a non-empty option is present, so
# ``Bare`` is reported) or the entry being refused at configuration time with
# an error naming the option.
# ---------------------------------------------------------------------------

_TAGS_OPTION = "acme.v1.tags"
_OWNER_OPTION = "acme.v1.owner"
_TAGS_RULE = "custom/tags-required"

#: A repeated and a singular method option, side by side.
_TAGS = """\
syntax = "proto3";

package acme.v1;

import "google/protobuf/descriptor.proto";

extend google.protobuf.MethodOptions {
  repeated string tags = 50001;
  string owner = 50002;
}
"""

#: ``Annotated`` carries both options and ``Bare`` neither.
_TAGGED_SERVICE = """\
syntax = "proto3";

package acme.v1;

import "acme/v1/tags.proto";

message Request {}

service Service {
  rpc Annotated(Request) returns (Request) {
    option (acme.v1.tags) = "x";
    option (acme.v1.owner) = "me";
  }
  rpc Bare(Request) returns (Request);
}
"""


def _lint_tagged_service(root: Path, option: str, *extra: str) -> Result:
    """Lint ``Service`` with one error-severity, presence-only custom rule on ``option``.

    ``option`` is the only variable between the C13-C2 pin and its control.
    ``extra`` is appended to the command line (the rule-pack pins below pass
    ``--rule-pack``). ``--no-builtin-rules`` leaves the custom rule as the only
    rule selected (see the module docstring).
    """
    proto_root = root / "proto"
    _write_tree(
        proto_root, {"acme/v1/tags.proto": _TAGS, "acme/v1/service.proto": _TAGGED_SERVICE}
    )
    config = root / "pyproject.toml"
    config.write_text(
        textwrap.dedent(
            f"""\
            [[tool.protokit.lint.custom_annotation_rules]]
            rule_suffix   = "tags-required"
            option        = "{option}"
            element_kinds = ["method"]
            severity      = "error"
            """
        ),
        encoding="utf-8",
    )
    service = str(proto_root / "acme/v1/service.proto")
    flags = ("--config", str(config), "--no-builtin-rules", *extra)
    return _lint(*flags, "--proto", service, "-I", str(proto_root))


def _reports_bare_and_exits_1(result: Result) -> bool:
    """Whether the run is the custom rule's report on ``Bare`` and nothing else."""
    payload = _payload(result)
    findings = [
        (f["rule_id"], f["severity"], f["violation_kind"], f["location"])
        for f in payload["findings"]
    ]
    return (
        result.exit_code == 1
        and payload["runtime_warnings"] == []
        and len(findings) == 1
        and findings[0][:3] == (_TAGS_RULE, "error", "custom-annotation-absent")
        and findings[0][3].endswith("Service/Bare")
    )


def test_c13_c2_singular_option_reports_the_bare_method_and_exits_1_control(
    tmp_path: Path,
) -> None:
    """The same rule on the singular option runs: ``Bare`` is reported, exit 1."""
    result = _lint_tagged_service(tmp_path, _OWNER_OPTION)

    assert _reports_bare_and_exits_1(result), _outcome(result)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "C13-C2: owned by U24 (0.17.0). The presence-only custom annotation rule "
        "calls HasExtension, which protobuf refuses for a repeated extension, so "
        "every method is a rule_exception, no finding is reported and the run "
        "exits 2 with error[lint-analysis-incomplete]"
    ),
)
def test_c13_c2_presence_only_rule_on_a_repeated_option_runs_or_is_refused(
    tmp_path: Path,
) -> None:
    """A presence-only rule on a repeated option must run, or be refused up front.

    Either outcome counts as fixed: the rule runs (``Bare`` reported, exit 1,
    no runtime warning), or the configuration is refused before any report
    (exit 2, stderr names the option, nothing on stdout). Today's run renders
    a report holding two ``rule_exception`` warnings and no finding.
    """
    result = _lint_tagged_service(tmp_path, _TAGS_OPTION)

    if not result.stdout.strip():
        # No report: only a refusal that names the option is a fix. Any other
        # exit without a report (a compile that failed) is not this finding.
        if result.exit_code == 2 and _TAGS_OPTION in result.stderr:
            return
        pytest.fail(f"no report, and not a refusal naming the option: {_outcome(result)}")
    rule_exceptions = _skips(result, "rule_exception")
    if not rule_exceptions and not _reports_bare_and_exits_1(result):
        # Not today's shape and not the fix (say, the rule now skipped with a
        # warning and the run exited 0): the finding moved, so fail red.
        pytest.fail(f"C13-C2 moved: no rule_exception, not the fixed report: {_outcome(result)}")
    assert not rule_exceptions and _reports_bare_and_exits_1(result), (
        f"the presence-only rule on {_TAGS_OPTION} did not run "
        f"({[w['message'] for w in rule_exceptions]}): {_outcome(result)}"
    )


# ---------------------------------------------------------------------------
# Lint's ``--rule-pack`` loader — a pack that calls ``sys.exit(0)`` while its
# ``RULES`` are read
#
# Pinned 2026-10-17 by maintainer ruling (2026-10-12), owned by U24 (0.17.0).
# No finding ID. ``_load_user_rule_pack`` guards the import of the pack for
# ``SystemExit``, but around ``engine.load_rule_pack(module)``, which iterates
# ``RULES``, it catches only ``DuplicateRuleError``, ``AttributeError`` and
# ``TypeError``. A ``RULES`` whose iteration calls ``sys.exit(0)`` therefore
# becomes the process exit code: the run exits 0 with nothing on stdout, here
# on a schema with an error-level finding (exit 1 without the pack). The
# correct outcome is the one the import arm already gives: exit 2 with an
# ``error[lint-rule-pack-load]`` line naming the pack.
# ---------------------------------------------------------------------------

_EXITING_PACK = "c_lint_pack_exiting_while_rules_are_read"


class _RulesExitingWhenRead:
    """A ``RULES`` value whose iteration calls ``sys.exit(0)``."""

    def __iter__(self) -> Any:
        sys.exit(0)


class _RulesRaisingTypeErrorWhenRead:
    """A ``RULES`` value whose iteration raises ``TypeError``."""

    def __iter__(self) -> Any:
        raise TypeError("RULES could not be built")


def _lint_with_pack(root: Path, monkeypatch: pytest.MonkeyPatch, rules: object) -> Result:
    """Lint the tagged service (one error finding) with a pack whose ``RULES`` is ``rules``.

    ``rules`` is the only variable between the pin and its controls. The pack
    module is registered in ``sys.modules`` for this test only, so
    ``--rule-pack``'s import finds it.
    """
    module = types.ModuleType(_EXITING_PACK)
    module.RULES = rules  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, _EXITING_PACK, module)
    return _lint_tagged_service(root, _OWNER_OPTION, "--rule-pack", _EXITING_PACK)


def _names_the_pack_in_an_error_line(result: Result) -> bool:
    """Whether stderr has an ``error[...]`` line naming the pack.

    The load banner names the pack on every run, so the pack's name alone on
    stderr says nothing.
    """
    return any(
        line.startswith("error[") and _EXITING_PACK in line
        for line in result.stderr.splitlines()
    )


def test_rule_pack_with_empty_rules_leaves_the_error_finding_and_exit_1_control(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pack that loads and adds no rule: the schema's error finding exits 1."""
    result = _lint_with_pack(tmp_path, monkeypatch, ())

    assert _reports_bare_and_exits_1(result), _outcome(result)


def test_rule_pack_raising_while_rules_are_read_exits_2_naming_the_pack_control(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ``RULES`` that raises ``TypeError`` when read: exit 2, the pack named."""
    result = _lint_with_pack(tmp_path, monkeypatch, _RulesRaisingTypeErrorWhenRead())

    assert result.exit_code == 2, _outcome(result)
    assert "error[lint-rule-pack-load]" in result.stderr, _outcome(result)
    assert _names_the_pack_in_an_error_line(result), _outcome(result)


@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "Lint rule-pack load (ruling 2026-10-12, no finding ID): owned by U24 "
        "(0.17.0). _load_user_rule_pack guards the pack's import for SystemExit "
        "but not engine.load_rule_pack, which iterates RULES, so a RULES whose "
        "iteration calls sys.exit(0) ends the run with exit 0 and no output on a "
        "schema with an error-level finding"
    ),
)
def test_rule_pack_exiting_while_rules_are_read_exits_2_naming_the_pack(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A pack that ends the run while its rules are read is a load error, not a verdict."""
    result = _lint_with_pack(tmp_path, monkeypatch, _RulesExitingWhenRead())

    if result.exit_code != 0 and not (
        result.exit_code == 2 and _names_the_pack_in_an_error_line(result)
    ):
        # Neither today's exit 0 nor the fix (say, the pack dropped without a
        # word and the run exited 1 on the schema's finding): fail red.
        pytest.fail(f"the rule-pack load finding moved: {_outcome(result)}")
    assert result.exit_code == 2, (
        f"a pack calling sys.exit(0) while RULES are read decided the exit code: "
        f"{_outcome(result)}"
    )
    assert _names_the_pack_in_an_error_line(result), _outcome(result)


# ---------------------------------------------------------------------------
# C02-C2 lint twin — a custom annotation rule whose option is a sub-field path
#
# Pinned 2026-10-18, owned by U24 (0.17.0). The synthetic rule's closure looks
# its option up with a bare ``pool.FindExtensionByName(option)``. Pure-Python
# resolves ``acme.v1.rules.max`` to the file-scope extension ``acme.v1.max``
# when ``acme.v1.rules`` is itself an extension, and the rule then answers from
# that sibling: it reports ``RulesOnly``, which sets the named path, and passes
# ``MaxOnly``, which does not. upb raises ``KeyError`` for the name, so the
# rule is skipped with ``custom_annotation_extension_unresolved``. That skip is
# V36's (it exits 2 since 0.17.0) and is not what this pin is about.
# ``protokit.options._extension_named`` has the guard the closure lacks:
# ``KeyError`` unless the found extension's ``full_name`` is the name asked for.
# ---------------------------------------------------------------------------

_PURE_PYTHON_BACKEND = api_implementation.Type() == "python"
_SIBLING_OPTION = "acme.v1.max"
_SUB_FIELD_OPTION = "acme.v1.rules.max"
_MAX_RULE = "custom/max-required"

#: A message-typed method option with a field ``max``, and a sibling
#: file-scope option also named ``max``.
_RULES = """\
syntax = "proto3";

package acme.v1;

import "google/protobuf/descriptor.proto";

message Rules {
  int32 max = 1;
}

extend google.protobuf.MethodOptions {
  Rules rules = 50001;
  int32 max = 50002;
}
"""

#: ``RulesOnly`` sets only ``(acme.v1.rules).max``; ``MaxOnly`` sets only
#: ``(acme.v1.max)``. A rule that reads one of the two options reports the
#: other method, so the report shows which option the rule read.
_RULED_SERVICE = """\
syntax = "proto3";

package acme.v1;

import "acme/v1/rules.proto";

message Request {}

service Service {
  rpc RulesOnly(Request) returns (Request) {
    option (acme.v1.rules).max = 5;
  }
  rpc MaxOnly(Request) returns (Request) {
    option (acme.v1.max) = 5;
  }
}
"""


def _lint_ruled_service(root: Path, option: str) -> Result:
    """Lint ``Service`` with one error-severity, presence-only custom rule on ``option``.

    ``option`` is the only variable between the C02-C2 pin and its control.
    ``--no-builtin-rules`` leaves the custom rule as the only rule selected
    (see the module docstring).
    """
    proto_root = root / "proto"
    _write_tree(
        proto_root, {"acme/v1/rules.proto": _RULES, "acme/v1/service.proto": _RULED_SERVICE}
    )
    config = root / "pyproject.toml"
    config.write_text(
        textwrap.dedent(
            f"""\
            [[tool.protokit.lint.custom_annotation_rules]]
            rule_suffix   = "max-required"
            option        = "{option}"
            element_kinds = ["method"]
            severity      = "error"
            """
        ),
        encoding="utf-8",
    )
    service = str(proto_root / "acme/v1/service.proto")
    flags = ("--config", str(config), "--no-builtin-rules")
    return _lint(*flags, "--proto", service, "-I", str(proto_root))


def _reported_methods(result: Result) -> list[str]:
    """The methods the max rule reports as lacking its option, by name.

    Fails red (``Failed``, not ``AssertionError``) on a finding from another
    rule or of another kind, so an unexpected report cannot read as the defect.
    """
    methods = []
    for finding in _payload(result)["findings"]:
        if (finding["rule_id"], finding["severity"], finding["violation_kind"]) != (
            _MAX_RULE,
            "error",
            "custom-annotation-absent",
        ):
            pytest.fail(f"unexpected finding {finding!r}: {_outcome(result)}")
        methods.append(finding["location"].rpartition("/")[2])
    return methods


def test_c02_c2_sibling_extension_rule_reports_the_method_without_it_control(
    tmp_path: Path,
) -> None:
    """The rule on ``acme.v1.max`` itself reports ``RulesOnly``, on both backends.

    This is the report the pin's defect reproduces for the sub-field path, so
    the control also shows what answering from the sibling looks like.
    """
    result = _lint_ruled_service(tmp_path, _SIBLING_OPTION)

    assert _reported_methods(result) == ["RulesOnly"], _outcome(result)
    assert _payload(result)["runtime_warnings"] == [], _outcome(result)
    assert result.exit_code == 1, _outcome(result)


@pytest.mark.xfail(
    condition=_PURE_PYTHON_BACKEND,
    strict=True,
    raises=AssertionError,
    reason=(
        "C02-C2 lint twin: owned by U24 (0.17.0). The custom annotation rule's "
        "closure resolves its option with a bare FindExtensionByName, which under "
        "pure-Python returns the sibling extension acme.v1.max for acme.v1.rules.max, "
        "so the rule reports the method that sets the named path"
    ),
)
def test_c02_c2_sub_field_option_does_not_answer_from_the_sibling_extension(
    tmp_path: Path,
) -> None:
    """A rule on ``acme.v1.rules.max`` must not report what ``acme.v1.max`` says.

    Three outcomes count as fixed, so the pin flips on whichever remedy U24
    picks. First, the name does not resolve: no finding and the rule's
    ``custom_annotation_extension_unresolved`` skip on the report. That is
    upb's outcome today. Exit 0 and exit 2 are both accepted there, so V36's
    fix (gating that skip at exit 2) neither flips nor breaks this pin.
    Second, the rule reads the sub-field: ``MaxOnly`` reported alone, exit 1.
    Third, the entry is refused at configuration time: exit 2, nothing on
    stdout, and stderr names the option. Today's pure-Python report is the
    defect: ``RulesOnly`` alone, no runtime warning, exit 1. That fails the
    assertion. Any other shape (a ``rule_exception``, a compile failure, a
    finding from another rule) fails red through ``pytest.fail``, and so does
    an ``AssertionError`` raised inside lint, which would otherwise match
    ``raises=`` and read as the defect.
    """
    try:
        result = _lint_ruled_service(tmp_path, _SUB_FIELD_OPTION)
    except AssertionError as exc:
        pytest.fail(f"lint itself raised AssertionError, not the C02-C2 outcome: {exc!r}")

    if not result.stdout.strip():
        if result.exit_code == 2 and _SUB_FIELD_OPTION in result.stderr:
            return
        pytest.fail(f"no report, and not a refusal naming the option: {_outcome(result)}")
    reported = _reported_methods(result)
    warnings = [(w["category"], w["rule_id"]) for w in _payload(result)["runtime_warnings"]]
    unresolved = [("custom_annotation_extension_unresolved", _MAX_RULE)]
    skipped = warnings == unresolved and reported == [] and result.exit_code in (0, 2)
    reads_the_sub_field = warnings == [] and reported == ["MaxOnly"] and result.exit_code == 1
    from_the_sibling = warnings == [] and reported == ["RulesOnly"] and result.exit_code == 1
    if not (skipped or reads_the_sub_field or from_the_sibling):
        pytest.fail(f"C02-C2 lint twin moved: not the defect, not a fix: {_outcome(result)}")
    assert skipped or reads_the_sub_field, (
        f"the rule on {_SUB_FIELD_OPTION} answered from the sibling extension "
        f"{_SIBLING_OPTION} and reported {reported}: {_outcome(result)}"
    )


# ---------------------------------------------------------------------------
# V36 — the ways out that the CHANGELOG and the README name, run end to end
# ---------------------------------------------------------------------------


def test_v36_a_rule_turned_off_is_not_selected_so_its_skip_does_not_gate(tmp_path: Path) -> None:
    """``--disable-rule`` unloads the rule, so there is no selected rule left to skip.

    ``imports/unused`` is off in both runs: it reads an import used only by a
    custom option as unused, which would exit 1 whatever the custom rule did.
    """
    option = _UNRESOLVED_OPTIONS[1]
    quiet = ("--disable-rule", "imports/unused")
    gated = _lint_audited_service(tmp_path / "on", option, *quiet, builtin_rules=True)
    assert _skips(gated, "custom_annotation_extension_unresolved"), _outcome(gated)
    assert gated.exit_code == 2, _outcome(gated)
    off = _lint_audited_service(
        tmp_path / "off", option, *quiet, "--disable-rule", _CUSTOM_RULE, builtin_rules=True,
    )
    assert _skips(off, "custom_annotation_extension_unresolved") == [], _outcome(off)
    assert off.exit_code == 0, _outcome(off)


#: ``PingService`` without the import: nothing it compiles with defines the
#: option, so its rule skips unless the defining file is an input too.
_SERVICE_WITHOUT_THE_IMPORT = _SERVICE.replace('import "acme/v1/audit.proto";\n', "").replace(
    '    option (acme.v1.audit_level) = "high";\n', "",
)


def test_v36_naming_the_defining_file_as_an_input_lets_the_rule_run(tmp_path: Path) -> None:
    """The README's way out: name the file that defines the option as an input,
    and ``--exclude`` it from the report."""
    service = _SERVICE_WITHOUT_THE_IMPORT
    alone = _lint_audited_service(tmp_path / "alone", _AUDIT_OPTION, service=service)
    assert _skips(alone, "custom_annotation_extension_unresolved"), _outcome(alone)
    assert alone.exit_code == 2, _outcome(alone)
    named = str(tmp_path / "both/proto/acme/v1/audit.proto")
    both = _lint_audited_service(
        tmp_path / "both", _AUDIT_OPTION, "--proto", named, "--exclude", "acme/v1/audit.proto",
        service=service,
    )
    payload = _payload(both)
    assert payload["runtime_warnings"] == [], _outcome(both)
    assert sorted(f["location"].rsplit("/", 1)[-1] for f in payload["findings"]) == [
        "Audited", "Unaudited",
    ], _outcome(both)
    assert both.exit_code == 1, _outcome(both)
