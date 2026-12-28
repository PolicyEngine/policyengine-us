"""Montana's requalifying test uses exactly the numbers in MCA 39-51-2107.

The YAML cases check pay at each amount and one cent below. A share or multiple that is
off by too little to move the amount by a cent would not show there, so this compares
the parameters with the law's numbers directly.
"""

from policyengine_us.system import system


def test_mt_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.mt.dli.unemployment_insurance.eligibility
    for parameter, law in (
        (p.requalifying_high_quarter_share, 3 / 13),
        (p.requalifying_wba_multiple, 6),
    ):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
