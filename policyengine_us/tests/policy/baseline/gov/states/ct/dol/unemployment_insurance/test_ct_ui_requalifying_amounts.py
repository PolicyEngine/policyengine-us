"""Connecticut's requalifying test uses exactly the numbers in § 31-236(a)(8).

The YAML cases check pay just below and at each threshold. A multiple that is off by a
tiny fraction would show there only for very high pay, so this compares the parameters
with the law's numbers directly.
"""

from policyengine_us.system import system


def test_ct_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.ct.dol.unemployment_insurance.eligibility
    for parameter, law in (
        (p.requalifying_wba_multiple, 5),
        (p.requalifying_min_wages, 300),
    ):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
