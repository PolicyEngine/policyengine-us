"""Maine's requalifying test uses exactly the numbers in 26 M.R.S. § 1192-A(2)(F).

The YAML cases check pay a cent below and at the threshold. The weekly benefit amount
is in whole dollars between a minimum and a maximum, so a multiple that is off by a tiny
fraction can move every threshold by less than half a cent, which rounding to whole
cents hides. No case in dollars and cents would show that, so this compares the
parameter with the law's number directly.
"""

from policyengine_us.system import system


def test_me_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.me.dol.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_wba_multiple, 8),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
