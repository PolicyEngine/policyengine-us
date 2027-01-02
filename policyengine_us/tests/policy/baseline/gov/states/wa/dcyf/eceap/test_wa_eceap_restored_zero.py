"""PAO-45(1) permits the previous calendar year, including zero wages."""

import numpy as np
import pytest
from policyengine_core.tools.simulation_dumper import (
    dump_simulation,
    restore_simulation,
)

from policyengine_us.tests.test_wa_eceap_restored_income_year import STEADY, YEAR, build


@pytest.mark.parametrize(
    "prior, grant",
    [(True, True), (True, False), (False, False)],
    ids=["zero-wages-and-tanf", "zero-wages", "no-record"],
)
def test_restored_single_family_income_year(prior, grant, tmp_path):
    # $0 <= $139,313 × .68 × .36 = $34,103.82 < $93,000.
    # A full school-day place is $15,638. Without a record use current wages.
    family = ({2025: 0, 2026: 93_000}, 15_638.0000) if prior else STEADY
    simulation = build([family])
    if grant:
        simulation.set_input("tanf", 2025, [0])
    directory = str(tmp_path / "saved")
    dump_simulation(simulation, directory)
    restored = restore_simulation(directory, simulation.tax_benefit_system)
    np.testing.assert_array_equal(
        restored.calculate_add("wa_eceap", YEAR), [0, family[1]]
    )
