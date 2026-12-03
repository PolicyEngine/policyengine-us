from policyengine_us.model_api import *

from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.deductions.itemized.ny_itemizes import (
    ny_uses_itemized_deductions,
)


class ny_college_tuition_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "New York college tuition credit eligible"
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # (t)
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        itemizes = ny_uses_itemized_deductions(tax_unit, period, parameters)
        elects_credit = tax_unit("ny_elects_tuition_credit_when_itemizing", period)
        return ~itemizes | elects_credit
