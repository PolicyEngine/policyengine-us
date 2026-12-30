"""Child care costs in a survey, where each bill is already net of subsidies.

YAML builds household situations. These cases need a dataset.
"""

import numpy as np
import pandas as pd
import pytest

from policyengine_us import Microsimulation
from policyengine_us.data.dataset_schema import USSingleYearDataset

YEAR = 2026
BILLS = [1_200.0, 1_800.0, 3_000.0]


# OAC 340:10-3-33(3): the care paid in a month, at most $175 for a child of 8.
@pytest.mark.parametrize(
    "net_costs, expected",
    [
        # Every net cost is reported: $1,200 / 12, $600 / 12, and nothing paid.
        ([1_200.0, 600.0, 0.0], [100, 50, 0]),
        # A net cost of -0.0 is a blank, so the reported bill stands in for it:
        # $1,800 / 12 = $150, and $3,000 / 12 = $250 is over the limit.
        ([1_200.0, -0.0, -0.0], [100, 150, 175]),
    ],
)
def test_a_blank_net_cost_takes_the_reported_bill(net_costs, expected):
    people, homes = [1, 2, 3, 4, 5, 6], [1, 1, 2, 2, 3, 3]
    dataset = USSingleYearDataset(
        time_period=YEAR,
        person=pd.DataFrame(
            {
                "person_id": people,
                "person_household_id": homes,
                "person_tax_unit_id": homes,
                "person_spm_unit_id": homes,
                "person_family_id": homes,
                "person_marital_unit_id": people,
                "age": [30, 8] * 3,
            }
        ),
        household=pd.DataFrame(
            {
                "household_id": [1, 2, 3],
                "state_fips": [40] * 3,
                "household_weight": [1.0] * 3,
            }
        ),
        tax_unit=pd.DataFrame({"tax_unit_id": [1, 2, 3]}),
        spm_unit=pd.DataFrame(
            {
                "spm_unit_id": [1, 2, 3],
                "childcare_expenses": net_costs,
                "spm_unit_pre_subsidy_childcare_expenses": BILLS,
            }
        ),
        family=pd.DataFrame({"family_id": [1, 2, 3]}),
        marital_unit=pd.DataFrame({"marital_unit_id": people}),
    )
    simulation = Microsimulation(dataset=dataset, dataset_end_year=YEAR)
    deduction = simulation.calculate("ok_tanf_dependent_care_deduction", f"{YEAR}-01")
    np.testing.assert_allclose(np.asarray(deduction), expected, atol=0.01)
