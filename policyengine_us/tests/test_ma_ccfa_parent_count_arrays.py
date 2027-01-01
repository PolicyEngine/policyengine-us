"""Massachusetts child care aid when a whole array of child counts replaces the entries.

606 CMR 10.02 and 10.04 count a child's parents in the home and leave out a roommate.
An array that is set for everybody after the calculation was built is an answer for
everybody, also if it repeats a home's entries. An older entry doesn't go before it,
and another home never changes that.
"""

import numpy as np
import pytest
from policyengine_core.periods import period as to_period
from policyengine_core.reforms import Reform
from policyengine_us import Simulation

COUNT = "own_children_in_household"
PEOPLE = {"parent": 33, "other": 36, "child": 4}
PARENT_ONLY, BOTH_ADULTS = [True, False, False], [True, True, False]
# The entries of the parent and of the other adult.
BLANK, ENTERED = ({}, {}), ({2026: 1}, {})
OLDER_1, OLDER_0 = ({2026: 1}, {2025: 1}), ({2026: 1}, {2025: 0})
ENTRIES = {"blank": BLANK, "entered": ENTERED, "older 1": OLDER_1, "older 0": OLDER_0}


def homes(entries, **more):
    """Homes of a parent, another adult and a child, with the two adults' own entries."""
    situation = {"people": {}, "tax_units": {}, "spm_units": {}, "households": {}}
    for home, counts in enumerate(entries):
        names = {name: f"{name}{home}" for name in PEOPLE}
        for name, age in PEOPLE.items():
            situation["people"][names[name]] = {"age": {2026: age}}
        for name, count in zip(("parent", "other"), counts):
            if count:
                situation["people"][names[name]][COUNT] = count
        for label, members in (("family", ("parent", "child")), ("alone", ("other",))):
            situation["tax_units"][f"{label}{home}"] = {
                "members": [names[name] for name in members]
            }
        everybody = list(names.values())
        situation["spm_units"][f"unit{home}"] = {"members": everybody}
        situation["households"][f"home{home}"] = {
            "members": everybody,
            "state_code": {2026: "MA"},
        }
    return situation | more


def counted(simulation):
    values = np.asarray(simulation.calculate("ma_ccfa_is_parent", 2026))
    return values.reshape(-1, len(PEOPLE)).tolist()


@pytest.mark.parametrize("beside", [None, *ENTRIES], ids=lambda x: f"beside {x}")
@pytest.mark.parametrize("entries", ENTRIES)
@pytest.mark.parametrize("period", ["2026", "year:2026:2"])
def test_an_array_for_everybody_replaces_the_entries(entries, beside, period):
    both = [ENTRIES[entries]] + ([ENTRIES[beside]] if beside else [])
    for array, expected in (
        ([1, 0, 0], PARENT_ONLY),
        ([1, 1, 0], BOTH_ADULTS),
        # With 0 for everybody, nobody is known as a parent and every filer counts.
        ([0, 0, 0], BOTH_ADULTS),
    ):
        simulation = Simulation(situation=homes(both))
        simulation.set_input(COUNT, period, np.array(array * len(both)))
        assert counted(simulation) == [expected] * len(both), array


def test_an_array_set_on_the_holder_replaces_the_entries():
    simulation = Simulation(situation=homes([OLDER_1]))
    simulation.get_holder(COUNT).set_input(to_period(2026), np.array([1, 0, 0]))
    assert counted(simulation) == [PARENT_ONLY]


def test_an_array_set_in_a_branch_replaces_the_entries_there():
    simulation = Simulation(situation=homes([OLDER_1]))
    branch = simulation.get_branch("array")
    branch.set_input(COUNT, "2026", np.array([1, 0, 0]))
    assert counted(branch) == [PARENT_ONLY]
    assert counted(simulation) == [BOTH_ADULTS]


def test_the_entries_hold_with_a_reform_and_in_a_branch():
    """Without a later array, the other adult's 1 for 2025 holds beside the newer entry."""
    reform = Reform.from_dict(
        {
            "gov.irs.credits.ctc.refundable.fully_refundable": {
                "2026-01-01.2026-12-31": True
            }
        },
        country_id="us",
    )
    simulation = Simulation(situation=homes([OLDER_1, ENTERED]), reform=reform)
    for version in (simulation, simulation.baseline, simulation.get_branch("other")):
        assert counted(version) == [BOTH_ADULTS, PARENT_ONLY]


def test_axes_answer_for_their_home():
    """The other adult's count is 0 in the first copy of a home and 1 in the second.

    A second home has the same result in both copies.
    """
    axis = {"name": COUNT, "period": "2026", "min": 0, "max": 1, "count": 2, "index": 1}
    simulation = Simulation(situation=homes([OLDER_0, OLDER_1], axes=[[axis]]))
    assert counted(simulation) == [PARENT_ONLY, BOTH_ADULTS, BOTH_ADULTS, BOTH_ADULTS]


def working_homes(entries, **more):
    situation = homes(entries, **more)
    for i in range(len(entries)):
        situation["people"][f"parent{i}"].update(
            employment_income_before_lsr={2026: 48_000},
            weekly_hours_worked_before_lsr={2026: 40},
        )
        situation["people"][f"child{i}"].update(
            childcare_attending_days_per_month={2026: 20},
            childcare_hours_per_day={2026: 8},
            ma_ccfa_uncapped_daily_payment={2026: 660},
        )
        situation["spm_units"][f"unit{i}"][
            "spm_unit_pre_subsidy_childcare_expenses"
        ] = {2026: 13_200}
    return Simulation(situation=situation)


# $55 x 20 days less 8.05% of $4,000 above $1,763 ($1,803 from October).
# Nine months at $919.9215 and three at $923.1415 give $11,048.718.
def test_axis_zero_replaces_only_the_compared_adults_older_one():
    axis = {"name": COUNT, "period": "2026", "min": 0, "max": 1, "count": 2, "index": 1}
    simulation = working_homes([OLDER_1, OLDER_1], axes=[[axis]])
    assert counted(simulation) == [PARENT_ONLY, BOTH_ADULTS, BOTH_ADULTS, BOTH_ADULTS]
    assert simulation.calculate("ma_child_care_subsidies", 2026) == pytest.approx(
        [11_048.718, 0, 0, 0], abs=0.01
    )


def test_zero_replaces_a_stored_default_after_calculation():
    simulation = working_homes([OLDER_1])
    assert simulation.calculate("ma_child_care_subsidies", 2026)[0] == 0
    sibling = simulation.get_branch("unchanged")
    for period in ("2026", "2026-01"):
        branch = simulation.get_branch(period)
        branch.set_input(COUNT, period, np.array([1, 0, 0]))
        assert counted(branch) == [PARENT_ONLY]
        assert branch.calculate("ma_ccfa", "2026-01")[0] == pytest.approx(919.9215)
        assert branch.calculate("ma_child_care_subsidies", 2026)[0] == pytest.approx(
            11_048.718, abs=0.01
        )
    for unchanged in (simulation, sibling):
        assert counted(unchanged) == [BOTH_ADULTS]
        assert unchanged.calculate("ma_child_care_subsidies", 2026)[0] == 0


def test_december_holder_update_restores_only_december():
    simulation = working_homes([({2026: 1, "2026-12": 1}, {2025: 1})])
    assert simulation.calculate("ma_child_care_subsidies", 2026)[0] == 0
    simulation.get_holder(COUNT).set_input(to_period("2026-12"), np.array([1, 0, 0]))
    assert counted(simulation) == [BOTH_ADULTS]
    assert simulation.calculate("ma_ccfa", "2026-11")[0] == 0
    assert simulation.calculate("ma_ccfa", "2026-12")[0] == pytest.approx(923.1415)
    assert simulation.calculate("ma_child_care_subsidies", 2026)[0] == pytest.approx(
        923.1415
    )
