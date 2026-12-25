"""Kentucky's requalifying test uses exactly the number in KRS 341.355.

The YAML cases check pay just below and at the threshold. This compares the parameter
with the law's number directly, so that no small difference can pass.
"""

from policyengine_us.system import system


def test_ky_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.ky.elc.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_wba_multiple, 5),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
