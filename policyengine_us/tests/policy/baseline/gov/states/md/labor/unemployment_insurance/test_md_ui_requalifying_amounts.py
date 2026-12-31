"""Maryland's requalifying test uses exactly the number in Md. Code, Lab. & Empl. § 8-910.

The YAML cases check pay just below and at the threshold. This compares the parameter
with the law's number directly, so that no small difference can pass.
"""

from policyengine_us.system import system


def test_md_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.md.labor.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_wba_multiple, 10),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
