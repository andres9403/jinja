"""Reproduction tests for pallets/jinja#2069.

``meta.find_undeclared_variables`` documents that it returns the variables
"that will be looked up from the context at runtime". A name assigned with
``{% set %}`` in *every* branch of an ``{% if %}`` (i.e. there is an
``{% else %}``) and only read after the block can never take its value from
the context, so it must not be reported.

The ``test_repro_*`` tests are expected to FAIL on the 3.1.6 base. The
``test_control_*`` tests pin neighbouring behaviour that is already correct on
the base (the name *can* come from the context) and must keep passing.
"""

import pytest

from jinja2 import Environment
from jinja2 import meta


def undeclared(env, source):
    return meta.find_undeclared_variables(env.parse(source))


# Reproductions (expected to fail on the base) -------------------------------


def test_repro_reporter_example(env):
    """Template from the issue body, verbatim."""
    source = """\
{% if control == 'something' %}
    {% set output = 1 %}
{% elif control == 'something else' %}
    {% set output = 2 %}
{% else %}
    {% set output = 3 %}
{% endif %}
{{ output }}
"""
    assert undeclared(env, source) == {"control"}


def test_repro_minimal_if_else(env):
    """Smallest trigger: two branches, no ``elif``."""
    source = "{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}"
    assert undeclared(env, source) == {"c"}


def test_repro_multiple_elif_all_set(env):
    """More than one ``elif``: every branch still assigns the name."""
    source = (
        "{% if c == 1 %}{% set o = 1 %}"
        "{% elif c == 2 %}{% set o = 2 %}"
        "{% elif c == 3 %}{% set o = 3 %}"
        "{% else %}{% set o = 4 %}{% endif %}"
        "{{ o }}"
    )
    assert undeclared(env, source) == {"c"}


def test_repro_block_set_in_all_branches(env):
    """Block assignment (``AssignBlock``) instead of ``Assign`` in every branch."""
    source = (
        "{% if c %}{% set o %}x{% endset %}"
        "{% else %}{% set o %}y{% endset %}{% endif %}"
        "{{ o }}"
    )
    assert undeclared(env, source) == {"c"}


# Controls (already correct on the base; the name can come from the context) --


def test_control_set_only_in_if_branch(env):
    """No ``else``: when ``c`` is false, ``o`` is read from the context."""
    source = "{% if c %}{% set o = 1 %}{% endif %}{{ o }}"
    assert undeclared(env, source) == {"c", "o"}
    assert env.from_string(source).render(c=False, o="ctx") == "ctx"


def test_control_if_elif_without_else(env):
    source = (
        "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}{% endif %}"
        "{{ o }}"
    )
    assert undeclared(env, source) == {"c", "o"}


def test_control_one_branch_missing_set(env):
    """The ``elif`` branch does not assign, so ``o`` may come from the context."""
    source = (
        "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}"
        "{% else %}{% set o = 3 %}{% endif %}"
        "{{ o }}"
    )
    assert undeclared(env, source) == {"c", "o"}
    assert env.from_string(source).render(c=2, o="ctx") == "ctx"


def test_control_read_inside_branch_before_set(env):
    """Shape of #1253: ``a`` is read before being set, so it is undeclared."""
    source = (
        "{% if True %}{{ a.b }}{% set a = 1 %}"
        "{% elif False %}{% set a = 2 %}"
        "{% else %}{% set a = 3 %}{% endif %}"
        "{{ a }}"
    )
    assert undeclared(env, source) == {"a"}
    assert env.from_string(source).render(a={"b": 0}) == "01"


def test_control_read_before_if_block(env):
    """``o`` is read before the ``if``, so it is undeclared."""
    source = (
        "{{ o }}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}"
    )
    assert undeclared(env, source) == {"c", "o"}


# Expected-behavior matrix ---------------------------------------------------
# Each expectation was written from the documented contract ("variables that
# will be looked up from the context at runtime") before running it: a name is
# undeclared iff some execution path can read its value before assigning it.

MATRIX = [
    # Positive cases: assigned on every path before any read -> not reported.
    pytest.param(
        "{% for x in xs %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}"
        "{% endif %}{{ o }}{% endfor %}",
        {"xs", "c"},
        id="pos-inside-for",  # for body frame, no outer o
    ),
    pytest.param(
        "{% if a %}{% if b %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}"
        "{% else %}{% set o = 3 %}{% endif %}{{ o }}",
        {"a", "b"},
        id="pos-nested-if-else-in-branch",  # inner if/else covers the branch
    ),
    pytest.param(
        "{% if c %}{% set o, p = 1, 2 %}{% else %}{% set o, p = 3, 4 %}{% endif %}"
        "{{ o }}{{ p }}",
        {"c"},
        id="pos-tuple-set",  # both targets assigned on both paths
    ),
    pytest.param(
        "{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}",
        {"c"},
        id="pos-never-read",  # o is never read at all
    ),
    pytest.param(
        "{% macro m() %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}"
        "{% endif %}{{ o }}{% endmacro %}{{ m() }}",
        {"c"},
        id="pos-inside-macro",  # macro frame
    ),
    pytest.param(
        "{% if c %}{% set o %}x{% endset %}{% else %}{% set o = 2 %}{% endif %}"
        "{{ o }}",
        {"c"},
        id="pos-mixed-block-and-inline-set",
    ),
    pytest.param(
        "{% if c %}{% set o = 1 %}{% elif d %}{% set o = 2 %}"
        "{% elif e %}{% set o = 3 %}{% else %}{% set o = 4 %}{% endif %}{{ o }}",
        {"c", "d", "e"},
        id="pos-elif-tests-on-other-names",  # elif tests are still reported
    ),
    pytest.param(
        "{% if c %}{% set o = 1 %}{{ o }}{% set o = 2 %}"
        "{% else %}{% set o = 3 %}{% endif %}{{ o }}",
        {"c"},
        id="pos-read-in-branch-after-set",
    ),
    pytest.param(
        "{% if c %}{% set o = 1 %}{% set p = 1 %}{% else %}{% set o = 2 %}"
        "{% endif %}{{ o }}{{ p }}",
        {"c", "p"},
        id="pos-one-full-one-partial",  # p is missing on the else path
    ),
    pytest.param(
        "{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}"
        "{% if d %}{% set o = 3 %}{% else %}{% set o = 4 %}{% endif %}{{ o }}",
        {"c", "d"},
        id="pos-sequential-ifs",
    ),
    pytest.param(
        "{% with %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}"
        "{{ o }}{% endwith %}",
        {"c"},
        id="pos-inside-with",
    ),
    pytest.param(
        "{% block b %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}"
        "{% endif %}{{ o }}{% endblock %}",
        {"c"},
        id="pos-inside-block",
    ),
    pytest.param(
        "{% if c %}{% if d %}{% set o = 1 %}{% elif e %}{% set o = 2 %}"
        "{% else %}{% set o = 3 %}{% endif %}{% else %}{% set o = 4 %}{% endif %}"
        "{{ o }}",
        {"c", "d", "e"},
        id="pos-nested-elif-chain",
    ),
    # Negative cases / near-misses: some path reads o first -> still reported.
    pytest.param(
        "{% if a %}{% if b %}{% set o = 1 %}{% endif %}{% else %}{% set o = 3 %}"
        "{% endif %}{{ o }}",
        {"a", "b", "o"},
        id="neg-nested-if-without-else",  # a and not b leaves o unset
    ),
    pytest.param(
        "{% if c %}{% set o = 1 %}{% else %}{{ o }}{% set o = 2 %}{% endif %}{{ o }}",
        {"c", "o"},
        id="neg-read-in-else-before-set",
    ),
    pytest.param(
        "{% if c %}{% set o = 1 %}{% elif d %}{{ o }}{% set o = 2 %}"
        "{% else %}{% set o = 3 %}{% endif %}{{ o }}",
        {"c", "d", "o"},
        id="neg-read-in-elif-body-before-set",
    ),
    pytest.param(
        "{% if c %}{% set o = 1 %}{% elif o %}{% set o = 2 %}"
        "{% else %}{% set o = 3 %}{% endif %}{{ o }}",
        {"c", "o"},
        id="neg-read-in-elif-test",  # elif test runs before any set on its path
    ),
    pytest.param(
        "{% if o %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}",
        {"o"},
        id="neg-read-in-if-test",
    ),
    pytest.param(
        "{% if c %}{% set o = 1 %}{% elif d %}{% set o = 2 %}{% endif %}{{ o }}",
        {"c", "d", "o"},
        id="neg-elif-without-else",  # implicit else path
    ),
    pytest.param(
        "{% if c %}{% for x in xs %}{% set o = 1 %}{% endfor %}"
        "{% else %}{% set o = 2 %}{% endif %}{{ o }}",
        {"c", "xs", "o"},
        id="neg-set-only-in-for-scope",  # a set inside for does not leak out
    ),
    pytest.param(
        "{% if c %}{% set o, p = 1, 2 %}{% else %}{% set o = 3 %}{% endif %}"
        "{{ o }}{{ p }}",
        {"c", "p"},
        id="mixed-tuple-partial",  # o on both paths (positive), p on one (negative)
    ),
    # Neighbouring constructs whose results must not change.
    pytest.param(
        "{% set o = 0 %}{% for x in xs %}{% if c %}{% set o = 1 %}{% else %}"
        "{% set o = 2 %}{% endif %}{{ o }}{% endfor %}",
        {"xs", "c"},
        id="same-outer-name-alias",
    ),
    pytest.param(
        "{% set o = 0 %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}"
        "{% endif %}{{ o }}",
        {"c"},
        id="same-set-before-if",
    ),
    pytest.param(
        "{% macro m(o) %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}"
        "{% endif %}{{ o }}{% endmacro %}{{ m(0) }}",
        {"c"},
        id="same-macro-parameter",
    ),
    pytest.param(
        "{% for o in xs %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}"
        "{% endif %}{{ o }}{% endfor %}",
        {"xs", "c"},
        id="same-loop-target",
    ),
    pytest.param(
        "{% set ns = namespace() %}{% if c %}{% set ns.x = 1 %}{% else %}"
        "{% set ns.x = 2 %}{% endif %}{{ ns.x }}",
        {"c"},
        id="same-namespace-attribute",  # namespace is a global
    ),
    # Previously fixed scenario in this area (#1253).
    pytest.param(
        "{% if c %}{{ a.b }}{% set a = 1 %}{% elif d %}{% set a = 2 %}"
        "{% else %}{% set a = 3 %}{% endif %}{{ a }}",
        {"a", "c", "d"},
        id="prev-1253-read-before-set",
    ),
]


@pytest.mark.parametrize(("source", "expected"), MATRIX)
def test_matrix(env, source, expected):
    assert undeclared(env, source) == expected


@pytest.mark.parametrize(("source", "expected"), MATRIX)
def test_matrix_async(source, expected):
    env = Environment(enable_async=True)
    assert undeclared(env, source) == expected


def test_1253_render_unchanged(env):
    """The runtime behaviour fixed by #1253 is preserved."""
    tmpl = env.from_string(
        "{% if True %}{{ a.b }}{% set a = 1 %}"
        "{% elif False %}{% set a = 2 %}"
        "{% else %}{% set a = 3 %}{% endif %}"
        "{{ a }}"
    )
    assert tmpl.render(a={"b": 0}) == "01"


def test_all_branches_set_render(env):
    """A name set on every path renders the assigned value, not the context."""
    tmpl = env.from_string(
        "{% if c == 1 %}{% set o = 'one' %}{% elif c == 2 %}{% set o = 'two' %}"
        "{% else %}{% set o = 'other' %}{% endif %}{{ o }}"
    )
    assert [tmpl.render(c=c, o="ctx") for c in (1, 2, 3)] == ["one", "two", "other"]
