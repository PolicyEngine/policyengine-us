from policyengine_us.model_api import *


class de_dependent_personal_credit_units(Variable):
    value_type = int
    entity = TaxUnit
    label = "Delaware dependent personal credit units for combined separate filing"
    unit = "credit"
    definition_period = YEAR
    reference = (
        "https://revenuefiles.delaware.gov/2025/PITForms_Instructions/Instructions/PIT-RES_Instructions_2025-01.pdf#page=8",
        "https://delcode.delaware.gov/title30/c011/sc02/index.html#1110",
    )
    documentation = (
        "Spouses who file a Delaware combined separate return can split these "
        "personal credits for dependents between their columns."
    )
    defined_for = StateCode.DE

    def formula(tax_unit, period, parameters):
        total_units = tax_unit("exemptions_count", period)
        own_units = tax_unit("head_spouse_count_not_dependent_elsewhere", period)
        return max_(total_units - own_units, 0)
