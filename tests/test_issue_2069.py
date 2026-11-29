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
