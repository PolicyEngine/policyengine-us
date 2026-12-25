"""Colorado's requalifying test uses exactly the numbers in C.R.S. § 8-73-107(2).

The YAML cases check pay just below and at the amount. This compares the parameter with
the law's number directly, so that no small difference can pass.
"""

from policyengine_us.system import system


def test_co_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.co.cdle.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_wages, 2000),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
