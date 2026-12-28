"""Hawaii's requalifying test uses the five times in HRS 383-29(a)(5).

The YAML cases check pay at the threshold and one cent below. A multiple that is off by
too little to move the threshold by a cent would not show there, so this compares the
parameter with the law's number directly.
"""

from policyengine_us.system import system


def test_hi_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.hi.dlir.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_wba_multiple, 5),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
