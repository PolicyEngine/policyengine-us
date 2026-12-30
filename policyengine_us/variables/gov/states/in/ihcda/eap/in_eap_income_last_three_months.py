from policyengine_us.model_api import *


class in_eap_income_last_three_months(Variable):
    value_type = float
    default_value = -1
    entity = Person
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.IN
    label = "Indiana EAP countable income for the most recent three months"
    documentation = (
        "Enter the person's total income counted under Section 6 after its "
        "deductions for the most recent three months. Zero means no countable "
        "income. Leave at -1 to estimate from annual inputs."
    )
    reference = (
        # Section 6.
        "https://www.in.gov/ihcda/files/Indiana-LIHEAP-Intake-and-Operations-Program-Manual-PY2026.pdf#page=47",
        "https://www.in.gov/ihcda/files/Indiana%20LIHEAP%20Intake%20and%20Operations%20Program%20Manual%20PY2027%20Final2.pdf#page=43",
    )
