from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_credit_earned_income import (
    credit_earnings_by_role,
)
from policyengine_us.variables.gov.irs.credits.cdcc.min_head_spouse_earned import (
    lesser_head_spouse_earned,
)


class cdcc_credit_earned_income_limit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Earned income limit for the child and dependent care credit"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s21/#d"

    def formula(tax_unit, period, parameters):
        exclusion_limit = tax_unit("min_head_spouse_earned", period)
        if has_input_for_period(tax_unit.simulation, "min_head_spouse_earned", period):
            return exclusion_limit
        head, spouse = credit_earnings_by_role(tax_unit, period)
        credit_limit = lesser_head_spouse_earned(
            tax_unit, period, parameters, head, spouse
        )
        return max_(exclusion_limit, credit_limit)
