"""Part 2 counterfactual (diagnostic only, not a fix): base + pre-66587ce rule.

Tests H3/H4 from hw3/agent-log.md. `PRE_66587CE_BRANCH_UPDATE` below is
`Symbols.branch_update` exactly as it was in `66587ce~1`, which is in base
history (see hw3/evidence/22-rootcause-history.txt); only the type-annotation
spelling is kept as is. It is monkeypatched in-process over the base
implementation, and then pytest runs the Part 1 tests plus the issue-1253
regression test. `src/` is not modified. Run from the clone root:

    uv run --no-sync python hw3/diag/rc_counterfactual_pre66587ce.py

H3 predicts the same per-test outcomes as the 3.1.4 oracle
(hw3/evidence/09-repro-r1-oracle-3.1.4-tests.txt), plus a failure of the
issue-1253 test. H4 ("restoring the count skip is a correct fix") predicts
all tests pass.
"""

import sys
import typing as t

import pytest

import jinja2
from jinja2 import idtracking
from jinja2.idtracking import VAR_LOAD_ALIAS
from jinja2.idtracking import VAR_LOAD_RESOLVE


def PRE_66587CE_BRANCH_UPDATE(self, branch_symbols: t.Sequence["Symbols"]) -> None:  # noqa: F821
    stores: t.Dict[str, int] = {}
    for branch in branch_symbols:
        for target in branch.stores:
            if target in self.stores:
                continue
            stores[target] = stores.get(target, 0) + 1

    for sym in branch_symbols:
        self.refs.update(sym.refs)
        self.loads.update(sym.loads)
        self.stores.update(sym.stores)

    for name, branch_count in stores.items():
        if branch_count == len(branch_symbols):
            continue

        target = self.find_ref(name)  # type: ignore
        assert target is not None, "should not happen"

        if self.parent is not None:
            outer_target = self.parent.find_ref(name)
            if outer_target is not None:
                self.loads[target] = (VAR_LOAD_ALIAS, outer_target)
                continue
        self.loads[target] = (VAR_LOAD_RESOLVE, name)


print("jinja2:", jinja2.__version__, "from", jinja2.__file__, flush=True)
print("python:", sys.version.split()[0], flush=True)
print("Symbols.branch_update := pre-66587ce version (diagnostic counterfactual)")
idtracking.Symbols.branch_update = PRE_66587CE_BRANCH_UPDATE

sys.exit(
    pytest.main(
        [
            "-p",
            "no:cacheprovider",
            "-v",
            "--tb=line",
            "tests/test_issue_2069.py",
            "tests/test_regression.py::test_load_parameter_when_set_in_all_if_branches",
        ]
    )
)
