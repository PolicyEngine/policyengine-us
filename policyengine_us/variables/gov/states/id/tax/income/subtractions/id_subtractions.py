from policyengine_us.model_api import *


class id_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho subtractions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ID

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.id.tax.income.subtractions
        total_subtractions = add(tax_unit, period, p.subtractions)
        # Form 39R, line 19 (Idaho Code 63-3022Q)
        total_subtractions = total_subtractions + tax_unit(
            "id_long_term_care_premiums_subtraction", period
        )
        # Prevent negative subtractions from acting as additions
        return max_(0, total_subtractions)
