"""With the switch off, only stored data-year inputs need a Stage 1 check.

A tripwire over the switch-off cases in stage1_switch_off_cases.py: every
code object in tools/social_security/data_year_projection.py, and the
formulas of the five projection outputs, is watched with
``sys.monitoring`` (a module-attribute patch would miss the names the
variable modules bind on import). Without the projection's inputs none of
them may start. With them stored, only the check that refuses data-year
records nothing would pay may run, and each run returns the arrays of the
same run without them or raises ``Stage1InputError``.

The two-tree differential (the same cases at the merge base and at the
head) runs from that module as a script.
"""

import gc
import sys
import types

import numpy as np
import pytest

from policyengine_us.tests.microsimulation.stage1_switch_off_cases import (
    LOADERS,
    POLICIES,
    SCORING_YEAR,
    TARGETS,
    run_case,
)
from policyengine_us.tools.social_security.stage1_gate import DATA_YEAR_INPUTS

pytestmark = pytest.mark.skipif(
    not hasattr(sys, "monitoring"), reason="sys.monitoring needs Python 3.12"
)

# What runs with the switch off and a data-year input stored.
SWITCH_OFF_CHECK = {
    "check_switch_off_inputs",
    "_check_absent",
    "_check_keys",
    "_input_periods",
    "_record_presence_read",
    "_calendar_year",
    "_read",
    "_untagged",
    "_refuse",
}
OUTPUT_FORMULAS = (
    "social_security_retirement_projected",
    "social_security_retirement_projected_from_data_year",
    "social_security_retirement_data_year_pia",
    "social_security_retirement_grown",
    "social_security_retirement_grown_from_data_year",
)


def _codes(code):
    yield code
    for constant in code.co_consts:
        if isinstance(constant, types.CodeType):
            yield from _codes(constant)


def watched_codes():
    from policyengine_us.system import system
    from policyengine_us.tools.social_security import data_year_projection

    module = data_year_projection.__name__
    functions = [
        value
        for value in vars(data_year_projection).values()
        if isinstance(value, types.FunctionType) and value.__module__ == module
    ]
    for value in vars(data_year_projection).values():
        if isinstance(value, type) and value.__module__ == module:
            functions += [
                attribute
                for attribute in vars(value).values()
                if isinstance(attribute, types.FunctionType)
            ]
    for name in OUTPUT_FORMULAS:
        functions += [
            formula
            for formula in system.variables[name].formulas.values()
            if isinstance(formula, types.FunctionType)
        ]
    codes = {code for function in functions for code in _codes(function.__code__)}
    assert len(codes) > 20
    return codes


class Tripwire:
    """Records the qualified name of each watched code object that starts."""

    def __init__(self, codes):
        self.codes = codes
        self.started = set()

    def __enter__(self):
        monitoring = sys.monitoring
        self.tool = next(tool for tool in range(6) if monitoring.get_tool(tool) is None)
        monitoring.use_tool_id(self.tool, "stage1-switch-off-tripwire")
        monitoring.register_callback(
            self.tool, monitoring.events.PY_START, self._started
        )
        for code in self.codes:
            monitoring.set_local_events(self.tool, code, monitoring.events.PY_START)
        return self

    def _started(self, code, offset):
        self.started.add(code.co_qualname)

    def __exit__(self, *exc):
        monitoring = sys.monitoring
        for code in self.codes:
            monitoring.set_local_events(self.tool, code, 0)
        monitoring.register_callback(self.tool, monitoring.events.PY_START, None)
        monitoring.free_tool_id(self.tool)


@pytest.fixture(scope="module")
def codes():
    return watched_codes()


@pytest.fixture(scope="module", autouse=True)
def frozen_systems(codes):
    """Freeze what the module keeps, the base system among it, and run the
    collector only after each run and each case, so a collection walks only
    what that run made."""
    enabled = gc.isenabled()
    gc.collect()
    gc.freeze()
    gc.disable()
    yield
    gc.unfreeze()
    if enabled:
        gc.enable()


@pytest.fixture(autouse=True)
def release():
    """Collect what each case made once it ends."""
    yield
    gc.collect()


def test_the_tripwire_sees_the_projection_run(codes):
    """The watch fires when the projection runs: with the switch on, the
    same household reaches projection_basis and the output formulas."""
    from policyengine_core.reforms import Reform

    from policyengine_us import Simulation

    switch = Reform.from_dict(
        {
            "gov.simulation.project_reported_social_security_retirement": {
                "2024-01-01.2100-12-31": True
            }
        },
        country_id="us",
    )
    simulation = Simulation(
        situation={
            "people": {
                "p": {
                    "age": {2029: 70},
                    "social_security_retirement_data_year": {2029: 2024},
                    "social_security_retirement_data_year_reported": {2029: 20_000},
                }
            },
            "households": {"h": {"members": ["p"]}},
        },
        reform=switch,
    )
    with Tripwire(codes) as tripwire:
        simulation.calculate("social_security_retirement", 2029)
    assert {"projection_basis", "check_stage1_contract"} <= tripwire.started
    assert {
        qualname
        for qualname in tripwire.started
        if qualname.split(".")[0] in OUTPUT_FORMULAS
    }


@pytest.mark.parametrize("policy", POLICIES)
@pytest.mark.parametrize("loader", LOADERS)
def test_no_projection_code_runs_with_the_switch_off(loader, policy, codes):
    from policyengine_us.tools.social_security.data_year_projection import (
        Stage1InputError,
    )

    with Tripwire(codes) as tripwire:
        without = run_case(loader, policy, new=False, names=TARGETS)
    assert tripwire.started == set(), sorted(tripwire.started)

    with Tripwire(codes) as tripwire:
        with_inputs = run_case(loader, policy, new=True, names=TARGETS)
    outside = {
        qualname
        for qualname in tripwire.started
        if qualname.split(".")[0] not in SWITCH_OFF_CHECK
    }
    assert outside == set(), sorted(outside)
    for key, value in with_inputs.items():
        if isinstance(value, tuple) and value[0] == Stage1InputError.__name__:
            continue
        expected = without[key]
        if isinstance(expected, tuple):
            assert value == expected, key
        else:
            assert not isinstance(value, tuple), (key, value)
            np.testing.assert_array_equal(value, expected, err_msg=str(key))


# With the switch off, a data-year input stored at its default is a blank entry.
RETIREE = {"age": 70, "social_security_retirement": 20_000}
ZEROS = {name: 0 for name in DATA_YEAR_INPUTS}
FROM_2024 = {
    "social_security_retirement_data_year": 2024,
    "social_security_retirement_data_year_reported": 20_000,
    "social_security_retirement_data_year_age": 0,
}


def _amounts(*people):
    """Each target for ``people``, who live in one home."""
    from policyengine_us import Simulation

    simulation = Simulation(
        situation={
            "people": {
                f"p{i}": {name: {SCORING_YEAR: value} for name, value in person.items()}
                for i, person in enumerate(people)
            },
            "households": {"h": {"members": [f"p{i}" for i in range(len(people))]}},
        }
    )
    return {
        name: np.asarray(simulation.calculate(name, SCORING_YEAR)) for name in TARGETS
    }


def _assert_same(amounts, expected):
    assert expected["social_security_retirement"].min() > 0
    for name in TARGETS:
        np.testing.assert_array_equal(amounts[name], expected[name], err_msg=name)


def test_data_year_inputs_stored_at_zero_count_as_blank(codes):
    person = {**RETIREE, "birth_year": SCORING_YEAR - 70}
    expected = _amounts(person)
    with Tripwire(codes) as tripwire:
        amounts = _amounts({**person, **ZEROS})
    assert tripwire.started == set(), sorted(tripwire.started)
    _assert_same(amounts, expected)


def test_one_stored_data_year_has_everybody_checked():
    """One person's data year beside another's zeros: the other's birth_year is
    still refused, and without it both are paid their public amounts."""
    from policyengine_us.tools.social_security.data_year_projection import (
        Stage1InputError,
    )

    first, second = {**RETIREE, **FROM_2024}, {**RETIREE, **ZEROS}
    with pytest.raises(Stage1InputError, match="this simulation stores birth_year"):
        _amounts(first, {**second, "birth_year": SCORING_YEAR - 70})
    _assert_same(_amounts(first, second), _amounts(RETIREE, RETIREE))


def test_a_home_with_every_blank_entry_at_its_default_is_calculated():
    """policyengine.org's API stores the default of every yearly, monthly and
    eternal input that a household leaves out, for the household's year."""
    from policyengine_core.enums import Enum

    from policyengine_us import Simulation
    from policyengine_us.system import system

    def home():
        members = {"members": ["you"]}
        return {
            "people": {"you": {"age": {2026: 40}, "employment_income": {2026: 50_000}}},
            "families": {"family": {**members}},
            "marital_units": {"marital_unit": {**members}},
            "tax_units": {"tax_unit": {**members}},
            "spm_units": {"spm_unit": {**members}},
            "households": {"household": {**members, "state_name": {2026: "TX"}}},
        }

    filled = home()
    for name, variable in system.variables.items():
        default = variable.default_value
        if isinstance(default, Enum):
            default = default.name
        if (
            variable.is_input_variable()
            and variable.definition_period in ("year", "month", "eternity")
            and isinstance(default, (bool, int, float, str))
            and variable.value_type is not str
        ):
            for entries in filled[variable.entity.plural].values():
                entries.setdefault(name, {2026: default})
    assert set(DATA_YEAR_INPUTS) < set(filled["people"]["you"])
    blank, stored = (
        Simulation(situation=situation).calculate("household_net_income", 2026)
        for situation in (home(), filled)
    )
    assert blank[0] > 0
    np.testing.assert_array_equal(stored, blank)
