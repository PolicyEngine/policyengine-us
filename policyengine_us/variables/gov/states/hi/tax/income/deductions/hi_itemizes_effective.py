from policyengine_us.model_api import *


class hi_itemizes_effective(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Itemizes deductions on the Hawaii resident return"
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://files.hawaii.gov/tax/legal/hrs/hrs_235.pdf#page=10",
        "https://files.hawaii.gov/tax/forms/2025/n11ins.pdf#page=15",
    )

    def formula(tax_unit, period, parameters):
        required = tax_unit("hi_required_to_itemize", period)
        eligible = tax_unit("hi_itemized_deductions_eligible", period)
        election = tax_unit("hi_itemizes", period)
        return required | (eligible & election)
