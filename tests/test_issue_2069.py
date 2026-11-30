"""Reproduction tests for `https://github.com/pallets/jinja/issues/2069`.

``meta.find_undeclared_variables`` reports a name as undeclared even when
every branch of an ``{% if %}`` assigns it with ``set`` before it is read, so
the template never uses that name from the context.

The ``test_repro_*`` tests are expected to FAIL on the 3.1.6 base. The
``test_control_*`` tests pass on the base and pin neighbouring behaviour that
must not change: a name that is read before an assignment on some path, or
that is not assigned on every path, is still looked up from the context, and
rendering keeps falling back to the context on exactly those paths.

Not asserted here (out of the issue's scope, see ``hw3/agent-log.md``): names
assigned on only some paths and never read, and stores other than ``set``
(``macro``, ``import``) in every branch.
"""

import pytest

from jinja2 import DictLoader
from jinja2 import Environment
from jinja2 import meta

REPORTER_TEMPLATE = """\
{% if control == 'something' %}
    {% set output = 1 %}
{% elif control == 'something else' %}
    {% set output = 2 %}
{% else %}
    {% set output = 3 %}
{% endif %}
{{ output }}
"""


def test_repro_reporter_example(env):
    """The issue's example, verbatim."""
    ast = env.parse(REPORTER_TEMPLATE)
    assert meta.find_undeclared_variables(ast) == {"control"}


def test_repro_smallest_if_else_without_read(env):
    """Smallest trigger: constant test, both branches assign, no read."""
    ast = env.parse("{% if 1 %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}")
    assert meta.find_undeclared_variables(ast) == set()


def test_repro_minimal_if_else(env):
    """Minimal if/else followed by a read, as in the reporter's usage."""
    ast = env.parse(
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}"
    )
    assert meta.find_undeclared_variables(ast) == {"a"}


def test_repro_minimal_if_elif_else(env):
    """Smallest trigger with the reporter's if/elif/else shape."""
    ast = env.parse(
        "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}"
        "{% else %}{% set x = 3 %}{% endif %}{{ x }}"
    )
    assert meta.find_undeclared_variables(ast) == {"a", "b"}


def test_repro_if_elif_elif_else(env):
    """More than one elif, every branch assigns."""
    ast = env.parse(
        "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}{% elif c %}"
        "{% set x = 3 %}{% else %}{% set x = 4 %}{% endif %}{{ x }}"
    )
    assert meta.find_undeclared_variables(ast) == {"a", "b", "c"}


def test_repro_nested_if_else_covers_all_paths(env):
    """A nested if/else in the body and the outer else assign on every path."""
    ast = env.parse(
        "{% if a %}{% if b %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}"
        "{% else %}{% set x = 3 %}{% endif %}{{ x }}"
    )
    assert meta.find_undeclared_variables(ast) == {"a", "b"}


def test_repro_block_set_in_both_branches(env):
    """Block ``{% set %}...{% endset %}`` form in both branches."""
    ast = env.parse(
        "{% if a %}{% set x %}1{% endset %}{% else %}{% set x %}2{% endset %}"
        "{% endif %}{{ x }}"
    )
    assert meta.find_undeclared_variables(ast) == {"a"}


def test_repro_tuple_set_in_both_branches(env):
    """Tuple-unpacking ``set`` in both branches."""
    ast = env.parse(
        "{% if a %}{% set x, y = 1, 2 %}{% else %}{% set x, y = 3, 4 %}"
        "{% endif %}{{ x }}{{ y }}"
    )
    assert meta.find_undeclared_variables(ast) == {"a"}


def test_repro_if_else_inside_for_loop(env):
    """Same defect in a non-root frame (the loop body)."""
    ast = env.parse(
        "{% for i in seq %}"
        "{% if i %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}"
        "{% endfor %}"
    )
    assert meta.find_undeclared_variables(ast) == {"seq"}


def test_repro_if_else_inside_macro(env):
    """Same defect in a macro frame (``a`` is a macro parameter)."""
    ast = env.parse(
        "{% macro m(a) %}{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}"
        "{% endif %}{{ x }}{% endmacro %}{{ m(0) }}"
    )
    assert meta.find_undeclared_variables(ast) == set()


def test_repro_if_else_inside_block(env):
    """Same defect in a block frame."""
    ast = env.parse(
        "{% block b %}{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}"
        "{% endif %}{{ x }}{% endblock %}"
    )
    assert meta.find_undeclared_variables(ast) == {"a"}


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            "{% if a %}{% set x = 1 %}{% endif %}{{ x }}",
            {"a", "x"},
            id="if-without-else",
        ),
        pytest.param(
            "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}{% endif %}{{ x }}",
            {"a", "b", "x"},
            id="if-elif-without-else",
        ),
        pytest.param(
            "{% if a %}{% set x = 1 %}{% elif b %}{% else %}{% set x = 3 %}"
            "{% endif %}{{ x }}",
            {"a", "b", "x"},
            id="elif-branch-does-not-set",
        ),
        pytest.param(
            "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}{% elif c %}"
            "{% else %}{% set x = 4 %}{% endif %}{{ x }}",
            {"a", "b", "c", "x"},
            id="second-elif-does-not-set",
        ),
        pytest.param(
            "{% if a %}{% if b %}{% set x = 1 %}{% endif %}{% else %}"
            "{% set x = 2 %}{% endif %}{{ x }}",
            {"a", "b", "x"},
            id="nested-if-does-not-cover-all-paths",
        ),
        pytest.param(
            "{% if True %}{{ a.b }}{% set a = 1 %}"
            "{% elif False %}{% set a = 2 %}"
            "{% else %}{% set a = 3 %}{% endif %}"
            "{{ a }}",
            {"a"},
            id="if-body-reads-before-set",
        ),
        pytest.param(
            "{% if c %}{% set x = 1 %}{% elif d %}{{ x }}{% set x = 2 %}"
            "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
            {"c", "d", "x"},
            id="elif-body-reads-before-set",
        ),
        pytest.param(
            "{% if a %}{% set x = 1 %}{% elif x %}{% set x = 2 %}"
            "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
            {"a", "x"},
            id="elif-test-reads-before-set",
        ),
        pytest.param(
            "{% if a %}{% for i in seq %}{{ x }}{% endfor %}{% set x = 1 %}"
            "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
            {"a", "seq", "x"},
            id="for-body-in-branch-reads-before-set",
        ),
        pytest.param(
            "{% if a %}{% filter upper %}{{ x }}{% endfilter %}{% set x = 1 %}"
            "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
            {"a", "x"},
            id="filter-body-in-branch-reads-before-set",
        ),
        pytest.param(
            "{% set x = 0 %}{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}"
            "{% endif %}{{ x }}",
            {"a"},
            id="set-before-if",
        ),
    ],
)
def test_control_still_reported_when_context_is_used(env, source, expected):
    """Controls: pass on the base; a fix must keep them passing."""
    ast = env.parse(source)
    assert meta.find_undeclared_variables(ast) == expected


@pytest.mark.parametrize(
    ("source", "context", "expected"),
    [
        pytest.param(
            "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}{% elif c %}"
            "{% else %}{% set x = 4 %}{% endif %}{{ x }}",
            {"a": False, "b": False, "c": True, "x": "ctx"},
            "ctx",
            id="second-elif-does-not-set",
        ),
        pytest.param(
            "{% if a %}{% if b %}{% set x = 1 %}{% endif %}{% else %}"
            "{% set x = 2 %}{% endif %}{{ x }}",
            {"a": True, "b": False, "x": "ctx"},
            "ctx",
            id="nested-if-does-not-cover-all-paths",
        ),
        pytest.param(
            "{% if c %}{% set x = 1 %}{% elif d %}{{ x }}{% set x = 2 %}"
            "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
            {"c": False, "d": True, "x": "ctx"},
            "ctx2",
            id="elif-body-reads-before-set",
        ),
        pytest.param(
            "{% if a %}{% set x = 1 %}{% elif x %}{% set x = 2 %}"
            "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
            {"a": False, "x": "ctx"},
            "2",
            id="elif-test-reads-before-set",
        ),
        pytest.param(
            "{% if a %}{% for i in seq %}{{ x }}{% endfor %}{% set x = 1 %}"
            "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
            {"a": True, "seq": [0], "x": "ctx"},
            "ctx1",
            id="for-body-in-branch-reads-before-set",
        ),
        pytest.param(
            "{% if a %}{% filter upper %}{{ x }}{% endfilter %}{% set x = 1 %}"
            "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
            {"a": True, "x": "ctx"},
            "CTX1",
            id="filter-body-in-branch-reads-before-set",
        ),
        pytest.param(
            "{% if a %}{% set y %}{{ x }}{% endset %}{% set x = 1 %}{{ y }}"
            "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
            {"a": True, "x": "ctx"},
            "ctx1",
            id="set-block-in-branch-reads-before-set",
        ),
    ],
)
def test_control_render_falls_back_to_context(env, source, context, expected):
    """Controls: on paths that do not assign first, rendering must still use
    the context value; a fix must not turn these into undefined.
    """
    assert env.from_string(source).render(**context) == expected


@pytest.mark.parametrize(
    ("control", "expected"),
    [
        ("something", "1"),
        ("something else", "2"),
        ("anything", "3"),
    ],
)
def test_control_reporter_template_renders(env, control, expected):
    """Control: rendering is already correct and ignores ``output`` in the
    context; the defect is only in what ``meta`` reports.
    """
    tmpl = env.from_string(
        "{% if control == 'something' %}{% set output = 1 %}"
        "{% elif control == 'something else' %}{% set output = 2 %}"
        "{% else %}{% set output = 3 %}{% endif %}{{ output }}"
    )
    assert tmpl.render(control=control, output="from-context") == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            "{% if a %}{% include 'inc.html' %}{% set x = 'p' %}"
            "{% else %}{% set x = 'q' %}{% endif %}{{ x }}",
            "<X>p",
            id="include",
        ),
        pytest.param(
            "{% if a %}{% import 'lib.html' as L with context %}{{ L.show() }}"
            "{{ L.libv }}{% set x = 'p' %}{% else %}{% set x = 'q' %}{% endif %}"
            "{{ x }}",
            "[X]Xp",
            id="import-with-context",
        ),
        pytest.param(
            "{% if a %}{% from 'lib.html' import show with context %}{{ show() }}"
            "{% set x = 'p' %}{% else %}{% set x = 'q' %}{% endif %}{{ x }}",
            "[X]p",
            id="from-import-with-context",
        ),
    ],
)
def test_control_other_template_reads_before_set(source, expected):
    """Control: a template included or imported with context before the
    branch assigns ``x`` still reads the context value.
    """
    env = Environment(
        loader=DictLoader(
            {
                "inc.html": "<{{ x }}>",
                "lib.html": "{% macro show() %}[{{ x }}]{% endmacro %}"
                "{% set libv = x %}",
            }
        )
    )
    assert env.from_string(source).render(a=True, x="X") == expected


# Expected-behavior matrix (Part 3). Every expectation follows the documented
# contract of ``find_undeclared_variables``: the names the template uses from
# the context on some execution path. ``matrix_meta_*`` cases are checked
# against a runtime oracle in ``hw3/diag/fix_oracle.py``.
IF_ELSE_X = "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}"

MATRIX_META = [
    # Positive: every path assigns the name before anything can read it.
    pytest.param(
        # A with block is its own frame; its if/else covers every path.
        "{% with %}" + IF_ELSE_X + "{% endwith %}",
        {"a"},
        id="positive-with-frame",
    ),
    pytest.param(
        # A filter block is its own frame.
        "{% filter upper %}" + IF_ELSE_X + "{% endfilter %}",
        {"a"},
        id="positive-filter-frame",
    ),
    pytest.param(
        # A call block body is its own frame; m is defined in the template.
        "{% macro m() %}{{ caller() }}{% endmacro %}"
        "{% call m() %}" + IF_ELSE_X + "{% endcall %}",
        {"a"},
        id="positive-call-block-frame",
    ),
    pytest.param(
        # A set block body is its own frame; out is assigned, then read.
        "{% set out %}" + IF_ELSE_X + "{% endset %}{{ out }}",
        {"a"},
        id="positive-set-block-frame",
    ),
    pytest.param(
        # The else block of a for loop is its own frame.
        "{% for i in seq %}{% else %}" + IF_ELSE_X + "{% endfor %}",
        {"a", "seq"},
        id="positive-for-else-frame",
    ),
    pytest.param(
        # Macro parameters a and b select the branch; c and d come from the
        # context at the call.
        "{% macro m(a, b) %}{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}"
        "{% else %}{% set x = 3 %}{% endif %}{{ x }}{% endmacro %}{{ m(c, d) }}",
        {"c", "d"},
        id="positive-elif-chain-in-macro",
    ),
    pytest.param(
        # The second if sees x already assigned by the first.
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}"
        "{% if b %}{% set x = 3 %}{% else %}{% set x = 4 %}{% endif %}{{ x }}",
        {"a", "b"},
        id="positive-two-ifs-each-cover-all-paths",
    ),
    pytest.param(
        # The elif branch covers its paths with a nested if/else.
        "{% if a %}{% set x = 1 %}{% elif b %}{% if c %}{% set x = 2 %}"
        "{% else %}{% set x = 3 %}{% endif %}{% else %}{% set x = 4 %}{% endif %}"
        "{{ x }}",
        {"a", "b", "c"},
        id="positive-nested-if-in-elif-covers-all-paths",
    ),
    pytest.param(
        # Reads inside each branch happen after that branch's assignment.
        "{% if a %}{% set x = 1 %}{{ x }}{% else %}{% set x = 2 %}{{ x }}"
        "{% endif %}",
        {"a"},
        id="positive-reads-in-branch-after-set",
    ),
    pytest.param(
        # The loop reads x after the branch assigned it.
        "{% if a %}{% set x = 1 %}{% for i in seq %}{{ x }}{% endfor %}"
        "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a", "seq"},
        id="positive-nested-scope-reads-after-set",
    ),
    pytest.param(
        # Set block with a filter in one branch, plain set in the other.
        "{% if a %}{% set x | upper %}v{% endset %}{% else %}{% set x = 'w' %}"
        "{% endif %}{{ x }}",
        {"a"},
        id="positive-filtered-set-block",
    ),
    pytest.param(
        # The loop body's if/else covers every path for y.
        "{% if a %}{% for i in seq %}{% if i %}{% set y = 1 %}{% else %}"
        "{% set y = 2 %}{% endif %}{{ y }}{% endfor %}{% endif %}",
        {"a", "seq"},
        id="positive-if-in-loop-in-if",
    ),
    # Near-misses: the name is read from the context on some path.
    pytest.param(
        # The test itself reads x before any branch runs.
        "{% if x %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"x"},
        id="near-miss-if-test-reads-name",
    ),
    pytest.param(
        # Each branch assigns a different name; the other one is unassigned.
        "{% if a %}{% set x = 1 %}{% else %}{% set y = 2 %}{% endif %}"
        "{{ x }}{{ y }}",
        {"a", "x", "y"},
        id="near-miss-each-branch-sets-other-name",
    ),
    pytest.param(
        # The loop runs before the if and reads x from the context.
        "{% for i in seq %}{{ x }}{% endfor %}" + IF_ELSE_X,
        {"a", "seq", "x"},
        id="near-miss-loop-reads-before-the-if",
    ),
    pytest.param(
        # The macro is called, and reads x, before the branch assigns x. It
        # is defined before the if so that m itself is not a name assigned
        # on only some paths (an out-of-scope case).
        "{% macro m() %}{{ x }}{% endmacro %}"
        "{% if a %}{{ m() }}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}"
        "{{ x }}",
        {"a", "x"},
        id="near-miss-macro-reads-before-set",
    ),
    pytest.param(
        # The with block reads x before the branch assigns it.
        "{% if a %}{% with %}{{ x }}{% endwith %}{% set x = 1 %}"
        "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a", "x"},
        id="near-miss-with-in-branch-reads-before-set",
    ),
    pytest.param(
        # The call block body reads x before the branch assigns it.
        "{% macro m() %}{{ caller() }}{% endmacro %}"
        "{% if a %}{% call m() %}{{ x }}{% endcall %}{% set x = 1 %}"
        "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a", "x"},
        id="near-miss-call-block-in-branch-reads-before-set",
    ),
    pytest.param(
        # The assignment reads the old value of x first.
        "{% if a %}{% set x = x ~ '1' %}{% else %}{% set x = '2' %}{% endif %}"
        "{{ x }}",
        {"a", "x"},
        id="near-miss-assignment-reads-own-name",
    ),
    pytest.param(
        # x is defined in the enclosing frame, so the loop never needs the
        # context for it.
        "{% set x = 0 %}{% for i in seq %}{% if i %}{% set x = 1 %}{% else %}"
        "{% set x = 2 %}{% endif %}{{ x }}{% endfor %}{{ x }}",
        {"seq"},
        id="near-miss-outer-frame-defines-name",
    ),
    pytest.param(
        # In the elif branch, the c-false path leaves x unassigned.
        "{% if a %}{% set x = 1 %}{% elif b %}{% if c %}{% set x = 2 %}{% endif %}"
        "{% else %}{% set x = 4 %}{% endif %}{{ x }}",
        {"a", "b", "c", "x"},
        id="near-miss-nested-if-in-elif-not-covering",
    ),
    pytest.param(
        # Setting a namespace attribute is not an assignment of a name.
        "{% set ns = namespace(v=0) %}{% if a %}{% set ns.v = 1 %}{% else %}"
        "{% set ns.v = 2 %}{% endif %}{{ ns.v }}",
        {"a"},
        id="near-miss-namespace-attribute",
    ),
]

MATRIX_RENDER = [
    # On each path below, x is read before it is assigned, so the context
    # value must still be used after any fix.
    pytest.param(
        "{% for i in seq %}{{ x }}{% endfor %}" + IF_ELSE_X,
        {"a": True, "seq": [0], "x": "ctx"},
        "ctx1",
        id="loop-reads-before-the-if",
    ),
    pytest.param(
        "{% if a %}{% macro m() %}{{ x }}{% endmacro %}{{ m() }}{% set x = 1 %}"
        "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "x": "ctx"},
        "ctx1",
        id="macro-in-branch-reads-before-set",
    ),
    pytest.param(
        "{% macro m() %}{{ x }}{% endmacro %}"
        "{% if a %}{{ m() }}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}"
        "{{ x }}",
        {"a": True, "x": "ctx"},
        "ctx1",
        id="macro-reads-before-set",
    ),
    pytest.param(
        "{% if a %}{% with %}{{ x }}{% endwith %}{% set x = 1 %}"
        "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "x": "ctx"},
        "ctx1",
        id="with-in-branch-reads-before-set",
    ),
    pytest.param(
        "{% macro m() %}{{ caller() }}{% endmacro %}"
        "{% if a %}{% call m() %}{{ x }}{% endcall %}{% set x = 1 %}"
        "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "x": "ctx"},
        "ctx1",
        id="call-block-in-branch-reads-before-set",
    ),
    pytest.param(
        "{% if a %}{% set x = x ~ '1' %}{% else %}{% set x = '2' %}{% endif %}"
        "{{ x }}",
        {"a": True, "x": "ctx"},
        "ctx1",
        id="assignment-reads-own-name",
    ),
    pytest.param(
        "{% set x = 0 %}{% for i in seq %}{% if i %}{% set x = 1 %}{% else %}"
        "{% set x = 2 %}{% endif %}{{ x }}{% endfor %}{{ x }}",
        {"seq": [0, 1], "x": "ctx"},
        "210",
        id="outer-frame-defines-name",
    ),
    pytest.param(
        "{% if a %}{% set x = 1 %}{% elif b %}{% if c %}{% set x = 2 %}{% endif %}"
        "{% else %}{% set x = 4 %}{% endif %}{{ x }}",
        {"a": False, "b": True, "c": False, "x": "ctx"},
        "ctx",
        id="nested-if-in-elif-not-covering",
    ),
]


@pytest.mark.parametrize(("source", "expected"), MATRIX_META)
def test_matrix_meta(env, source, expected):
    assert meta.find_undeclared_variables(env.parse(source)) == expected


@pytest.mark.parametrize(("source", "context", "expected"), MATRIX_RENDER)
def test_matrix_render(env, source, context, expected):
    assert env.from_string(source).render(**context) == expected
