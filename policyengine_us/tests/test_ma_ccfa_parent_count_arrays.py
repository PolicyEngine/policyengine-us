"""Massachusetts child care aid when a whole array of child counts replaces the entries.

606 CMR 10.02 and 10.04 count a child's parents in the home and leave out a roommate.
A household's entries tell a blank from a 0. An array that is set for everybody after
the calculation was built is an answer for a home in which it has another value than 0
for somebody without an entry. An array that repeats the home's own entries can't be
told from them, so a blank stays a blank. Another home never changes which it is.
"""

import numpy as np
import pytest
from policyengine_us import Simulation

COUNT = "own_children_in_household"
PEOPLE = {"parent": 33, "roommate": 36, "child": 4}
BLANK, ENTERED = {}, {COUNT: {2026: 1}}
PARENT_ONLY, BOTH_ADULTS = [True, False, False], [True, True, False]


def homes(entries):
    """Homes of a parent, a roommate and a child. ``entries``: the parents' own."""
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


@pytest.mark.parametrize(
    "entries",
    [
        (BLANK,),
        (ENTERED,),
        (BLANK, BLANK),
        (BLANK, ENTERED),
        (ENTERED, BLANK),
        (ENTERED, ENTERED),
    ],
    ids=lambda entries: " and ".join("entry" if x else "blank" for x in entries),
)
@pytest.mark.parametrize("period", ["2026", "year:2026:2"])
def test_an_array_for_everybody_replaces_the_entries(entries, period):
    simulation = Simulation(situation=homes(entries))
    simulation.set_input(COUNT, period, np.array([1, 0, 0] * len(entries)))
    counted = np.asarray(simulation.calculate("ma_ccfa_is_parent", 2026))
    # Nobody has an entry for two years at once, so that array always shows.
    repeats = [bool(entry) and period == "2026" for entry in entries]
    expected = [BOTH_ADULTS if same else PARENT_ONLY for same in repeats]
    assert counted.reshape(-1, len(PEOPLE)).tolist() == expected
