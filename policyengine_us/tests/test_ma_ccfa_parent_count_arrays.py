"""Massachusetts child care aid when a whole array of child counts replaces the entries.

606 CMR 10.02 and 10.04 count a child's parents in the home and leave out a roommate.
A household's entries tell a blank from a 0. An array that is set for everybody after
the calculation was built is an answer for everybody.
"""

import numpy as np
import pytest
from policyengine_us import Simulation

COUNT = "own_children_in_household"
PEOPLE = {"parent": 33, "roommate": 36, "child": 4}


def two_homes(entries):
    """Two homes of a parent, a roommate and a child. ``entries``: the parents' own."""
    situation = {"people": {}, "tax_units": {}, "spm_units": {}, "households": {}}
    for home, entry in enumerate(entries):
        names = {name: f"{name}{home}" for name in PEOPLE}
        for name, age in PEOPLE.items():
            situation["people"][names[name]] = {"age": {2026: age}}
        situation["people"][names["parent"]].update(entry)
        for label, members in (
            ("family", ("parent", "child")),
            ("alone", ("roommate",)),
        ):
            situation["tax_units"][f"{label}{home}"] = {
                "members": [names[name] for name in members]
            }
        everybody = list(names.values())
        situation["spm_units"][f"unit{home}"] = {"members": everybody}
        situation["households"][f"home{home}"] = {
            "members": everybody,
            "state_code": {2026: "MA"},
        }
    return situation


@pytest.mark.parametrize("period", ["2026", "year:2026:2"])
@pytest.mark.parametrize(
    "entries",
    [({}, {}), ({}, {COUNT: {2026: 1}}), ({COUNT: {2026: 1}}, {})],
    ids=["no entry", "second home has an entry", "first home has an entry"],
)
def test_an_array_for_everybody_replaces_the_entries(entries, period):
    simulation = Simulation(situation=two_homes(entries))
    simulation.set_input(COUNT, period, np.array([1, 0, 0, 1, 0, 0]))
    counted = simulation.calculate("ma_ccfa_is_parent", 2026)
    assert np.asarray(counted).tolist() == [True, False, False, True, False, False]
