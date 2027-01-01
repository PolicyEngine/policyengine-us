"""South Carolina's requalifying test uses exactly the numbers in S.C. Code § 41-35-50.

The YAML cases check pay just below and at the threshold. This compares the parameter
with the law's number directly, so that no small difference can pass.
"""

from policyengine_us.system import system


def test_sc_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.sc.dew.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_wba_multiple, 8),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
