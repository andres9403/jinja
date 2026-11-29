"""Reproduction tests for `https://github.com/pallets/jinja/issues/2069`.

``meta.find_undeclared_variables`` reports a name as undeclared even when
every branch of an ``{% if %}`` assigns it before it is read, so the template
never uses that name from the context.

The ``test_repro_*`` tests are expected to FAIL on the 3.1.6 base. The
``test_control_*`` tests pass on the base and pin neighbouring behaviour that
must not change: a name that is read before an assignment on some path, or
that is not assigned on every path, is still looked up from the context.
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


def test_repro_minimal_if_else(env):
    """Smallest trigger: both branches of an if/else assign ``x``."""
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


def test_repro_if_else_inside_for_loop(env):
    """Same defect in a non-root frame (the loop body)."""
    ast = env.parse(
        "{% for i in seq %}"
        "{% if i %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}"
        "{% endfor %}"
    )
    assert meta.find_undeclared_variables(ast) == {"seq"}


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
