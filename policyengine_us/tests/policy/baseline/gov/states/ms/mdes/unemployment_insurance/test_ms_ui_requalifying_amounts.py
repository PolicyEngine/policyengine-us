"""Mississippi's requalifying test uses exactly the numbers in Miss. Code Ann. § 71-5-511(f).

The YAML cases check pay and work just below and at each threshold. A multiple that is
off by a tiny fraction would show there only for very high pay, so this compares the
parameters with the law's numbers directly.

The value is dated July 1, 2004, when the 2004 act that restated the section took
effect (House Bill 973, § 61). The multiple is older, but its first date is unverified.
"""

from policyengine_us.system import system


def test_ms_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.ms.mdes.unemployment_insurance.eligibility
    values = p.requalifying_wba_multiple.values_list
    assert {entry.instant_str: entry.value for entry in values} == {"2004-07-01": 8}
