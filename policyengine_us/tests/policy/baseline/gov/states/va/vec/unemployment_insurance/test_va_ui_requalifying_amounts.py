"""Virginia's requalifying test uses exactly the numbers in Va. Code § 60.2-614.

The YAML cases check the work just below and at each threshold. This compares the
parameters with the law's numbers directly, so that no small difference can pass.
"""

from policyengine_us.system import system


def test_va_ui_requalifying_amounts_equal_the_law():
    p = system.parameters.gov.states.va.vec.unemployment_insurance.eligibility
    for parameter, law in (
        (p.requalifying_days, 30),
        (p.requalifying_hours, 240),
    ):
        assert {entry.value for entry in parameter.values_list} == {law}, parameter.name
