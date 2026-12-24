"""District of Columbia's requalifying test uses exactly the numbers in D.C. Code § 51-107(c)(2).

The YAML cases check pay and work just below and at each threshold. A multiple that is
off by a tiny fraction would show there only for very high pay, so this compares the
parameters with the law's numbers directly.
"""

from policyengine_us.system import system


def test_dc_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.dc.does.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_wba_multiple, 10),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
