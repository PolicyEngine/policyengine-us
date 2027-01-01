"""Missouri's requalifying test uses exactly the numbers in RSMo § 288.060.4.

The YAML cases check pay just below and at each threshold. This compares the parameters
with the law's numbers directly, so that no small difference can pass.
"""

from policyengine_us.system import system


def test_mo_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.mo.dolir.unemployment_insurance.eligibility
    for parameter, law in (
        (p.requalifying_insured_wba_multiple, 5),
        (p.requalifying_any_work_wba_multiple, 10),
    ):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
