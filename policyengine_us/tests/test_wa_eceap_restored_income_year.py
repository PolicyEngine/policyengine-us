"""A saved and restored calculation keeps each ECEAP family's own income year.

A restored calculation has no list of what each family entered, only amounts,
with zero for a family that entered nothing. One family's wages of last year
must not turn another family's missing entry into a year without income.
"""

import numpy as np
import pytest
from policyengine_core.tools.simulation_dumper import (
    dump_simulation,
    restore_simulation,
)

from policyengine_us import Simulation

YEAR = 2026
# Wages by year and the value of the child's preschool place in 2026. With two
# people the limit is at least $139,313 x 0.68 x 0.36 = $34,103.82, and with a
# risk factor at most $146,816 x 0.68 x 0.50 = $49,917.44. $93,000 is above
# both. $14,500 is below, so the place is worth the full $15,638.
STEADY = ({YEAR: 93_000}, 0)
LOW = ({YEAR - 1: 14_500, YEAR: 14_500}, 15_638)


def build(families):
    people, groups = {}, {"spm_units": {}, "tax_units": {}, "households": {}}
    for number, (wages, _) in enumerate(families):
        members = [f"parent{number}", f"child{number}"]
        people[members[0]] = {"age": {YEAR: 35}, "employment_income": wages}
        people[members[1]] = {"age": {YEAR: 4}}
        for group in groups.values():
            group[f"group{number}"] = {"members": members}
        groups["spm_units"][f"group{number}"]["tanf"] = {YEAR: 0}
        groups["households"][f"group{number}"]["state_code"] = {YEAR: "WA"}
    return Simulation(situation={"people": people, **groups})


@pytest.mark.parametrize("families", [(STEADY, LOW), (LOW, STEADY), (STEADY,)])
def test_another_familys_wages_do_not_choose_the_year(families, tmp_path):
    expected = [value for _, place in families for value in (0, place)]
    simulation = build(families)
    directory = str(tmp_path / "saved")
    dump_simulation(simulation, directory)
    restored = restore_simulation(directory, simulation.tax_benefit_system)
    for run in (simulation, restored):
        places = np.asarray(run.calculate_add("wa_eceap", YEAR))
        np.testing.assert_allclose(places, expected, atol=0.05)
