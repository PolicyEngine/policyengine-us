from policyengine_us.model_api import *


class wi_non_refundable_credits_claimed(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin nonrefundable credits on the selected return"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/54m/d",
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleSB-Inst.pdf#page=7",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period):
        elected = tax_unit("wi_retirement_income_exclusion_elected", period)
        standard_credits = tax_unit("wi_non_refundable_credits", period)
        return where(elected, 0, standard_credits)
