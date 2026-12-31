"""Alaska's requalifying test uses the eight times in AS 23.20.381(g).

The YAML cases check pay at the threshold and one cent below. A multiple that is off by
too little to move the threshold by a cent would not show there, so this compares the
parameter with the law's number directly.
"""

from policyengine_us.system import system


def test_ak_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.ak.dol.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_wba_multiple, 8),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
