"""Ohio's requalifying test uses exactly the numbers in Ohio Revised Code 4141.01(R)(1).

The YAML cases check pay and work just below and at each threshold. A multiple that is
off by a tiny fraction would show there only for very high pay, so this compares the
parameters with the law's numbers directly.
"""

from policyengine_us.system import system


def test_oh_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.oh.odjfs.unemployment_insurance.eligibility
    for parameter, law in (
        (p.min_requalifying_weeks, 6),
        (p.requalifying_average_weekly_wage_multiple, 3),
    ):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
