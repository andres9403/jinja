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
