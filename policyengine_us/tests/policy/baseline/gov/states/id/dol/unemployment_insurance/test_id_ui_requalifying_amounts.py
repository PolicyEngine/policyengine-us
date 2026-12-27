"""Idaho's requalifying test uses exactly the numbers in Idaho Code § 72-1366(16).

The YAML cases check pay and work just below and at each threshold. A multiple that is
off by a tiny fraction would show there only for very high pay, so this compares the
parameters with the law's numbers directly. It also checks that six starts on July 1,
1998, when House Bill 426 raised the multiple from five and one-half.
"""

from policyengine_us.system import system


def test_id_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.id.dol.unemployment_insurance.eligibility
    for parameter, law in ((p.requalifying_wba_multiple, 6),):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name


def test_id_ui_requalifying_multiple_starts_with_house_bill_426():
    p = system.parameters.gov.states.id.dol.unemployment_insurance.eligibility
    entries = p.requalifying_wba_multiple.values_list
    assert min(entry.instant_str for entry in entries) == "1998-07-01"
