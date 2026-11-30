from policyengine_us.model_api import *


class or_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon adjusted gross income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = (
        "https://www.oregon.gov/dor/forms/FormsPubs/form-or-40_101-040_2025.pdf#page=3"
    )

    def formula(tax_unit, period, parameters):
        income = add(tax_unit, period, ["adjusted_gross_income", "or_additions"])
        other_subtractions = tax_unit("or_income_subtractions", period)
        schedule_1a = max_(0, tax_unit("or_schedule_1a_subtractions", period))
        manual_subtractions = tax_unit("or_other_subtractions", period)
        overlap = tax_unit("or_schedule_1a_subtraction_overlap", period)
        overlap_limit = min_(schedule_1a, min_(manual_subtractions, other_subtractions))
        return (
            income
            - other_subtractions
            - schedule_1a
            + max_(0, min_(overlap, overlap_limit))
        )
