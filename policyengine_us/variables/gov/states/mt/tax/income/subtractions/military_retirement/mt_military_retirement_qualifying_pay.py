from policyengine_us.model_api import *


class mt_military_retirement_qualifying_pay(Variable):
    value_type = float
    entity = Person
    label = "Taxable retirement pay that qualifies for Montana Form WMRE"
    definition_period = YEAR
    unit = USD
    default_value = -1
    documentation = (
        "Enter the current year's taxable military retirement pay "
        "from armed forces, National Guard or reserve service. For a "
        "part-year resident, enter only the amount received while a "
        "Montana resident. Enter zero if this stream fails its residency "
        "or timing requirements. A negative "
        "amount means no entry, so the exemption uses military_retirement_pay."
    )
    reference = "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=3"
    defined_for = StateCode.MT
