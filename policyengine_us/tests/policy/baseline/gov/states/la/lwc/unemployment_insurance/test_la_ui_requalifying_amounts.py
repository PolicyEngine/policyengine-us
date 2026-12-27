"""Louisiana's requalifying test uses exactly the numbers in R.S. 23:1601(9)(a).

The YAML cases check pay just below and at the threshold. This compares the parameters
with the law's numbers directly, so that no small difference can pass.
"""

from policyengine_us.system import system


def test_la_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.la.lwc.unemployment_insurance.eligibility
    for parameter, law in (
        (p.requalifying_high_quarter_share, 3 / 13),
        (p.requalifying_wba_multiple, 6),
    ):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
