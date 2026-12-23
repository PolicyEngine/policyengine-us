"""Tennessee's requalifying test uses exactly the numbers in Tenn. Code Ann. § 50-7-302(b)(1).

The YAML cases check pay just below and at the threshold. This compares the parameter
with the law's number directly, so that no small difference can pass.
"""

from policyengine_us.system import system


def test_tn_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.tn.dlwd.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_wba_multiple, 5),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
