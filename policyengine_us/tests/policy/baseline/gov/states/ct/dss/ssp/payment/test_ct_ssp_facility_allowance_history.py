"""Connecticut's Medicaid facility allowance from January 2011.

A YAML case cannot reach 2011: ct_ssp_personal_needs_allowance also reads the
married allowance, whose first value is July 2022, and the model backdates
parameters only to 2015. So this reads the parameter file, without building
the model.

DSS UP-11-10, pages 1-2, lowered the allowance from $69 to $60 on July 1, 2011.
DSS's letter of June 28, 2021 raised it from $60 to $75 on July 1, 2021.
"""

from datetime import date
from pathlib import Path

import pytest
import yaml

PARAMETERS = Path(__file__).parents[9] / "parameters"
ALLOWANCE = PARAMETERS / "gov/states/ct/dss/ssp/personal_needs_allowance.yaml"


@pytest.mark.parametrize(
    "day, amount",
    [
        (date(2011, 1, 1), 69),
        (date(2011, 6, 30), 69),
        (date(2011, 7, 1), 60),
        (date(2021, 6, 30), 60),
        (date(2021, 7, 1), 75),
    ],
)
def test_facility_allowance(day, amount):
    history = yaml.safe_load(ALLOWANCE.read_text())["MEDICAID_FACILITY"]
    assert history[max(start for start in history if start <= day)] == amount
