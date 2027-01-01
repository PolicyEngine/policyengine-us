"""Rhode Island's requalifying test uses the 80 in R.I. Gen. Laws § 28-44-11(b)(2).

The YAML cases check pay at the threshold and one cent below. A multiple that is off by
too little to move the threshold by a cent would not show there, so this compares the
parameter with the law's number directly.
"""

from policyengine_us.system import system


def test_ri_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.ri.dlt.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_multiplier, 80),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
