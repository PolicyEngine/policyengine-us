"""Washington's copy of the federal EITC limits must match the federal amounts.

RCW 82.08.0206(2)(d) uses the Internal Revenue Code as of June 9, 2022, whose
indexing gives the same amounts as current federal law. Washington holds its own
copy so that a federal reform does not move it. This test fails when a new IRS
amount reaches only one of the two copies, which a household case would catch
only in the years and family sizes it covers. If Congress changes the credit,
the copies should part, and the years compared here should end before the change.

It reads the shared system's parameters and builds no simulation.
"""

import pytest
from policyengine_core.parameters import Parameter

from policyengine_us.system import system

FEDERAL = system.parameters.gov.irs.credits.eitc
WASHINGTON = system.parameters.gov.states.wa.tax.income.credits.working_families_tax_credit.federal_eitc
YEARS = range(2015, 2101)


def _values(node):
    return {
        parameter.name.removeprefix(node.name): [
            parameter(f"{year}-01-01") for year in YEARS
        ]
        for parameter in node.get_descendants()
        if isinstance(parameter, Parameter)
    }


@pytest.mark.parametrize(
    "path",
    [
        "max",
        "phase_out.start",
        "phase_out.joint_bonus",
        "phase_out.rate",
        "phase_out.max_investment_income",
    ],
)
def test_washington_copy_matches_federal_amounts(path):
    federal, washington = FEDERAL, WASHINGTON
    for part in path.split("."):
        federal, washington = getattr(federal, part), getattr(washington, part)
    if isinstance(federal, Parameter):
        for year in YEARS:
            assert washington(f"{year}-01-01") == federal(f"{year}-01-01"), year
        return
    expected = _values(federal)
    assert expected
    assert _values(washington) == expected
